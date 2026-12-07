"""Lab 21 — Card-authorisation similarity lookup under banking constraints. One CLI for every part.

    python lab.py prepare                                   # Cohere parquet -> npy, verify ground truth
    python lab.py bank-prepare                              # PaySim subset + branch generator
    python lab.py fraud  --index none                       # Part A/B3: exact kNN fraud baseline
    python lab.py fraud  --index hnsw --opt m=16,ef_construction=64   # Part B3: recall vs catch rate
    python lab.py build  --engine pg-hnsw --opt m=16,ef_construction=64
    python lab.py sweep  --engine pg-hnsw                   # Part B: recall vs QPS curve
    python lab.py ramp   --engine pg-hnsw --set ef_search=40   # Part A: concurrency knee, Little's law
    python lab.py branch                                    # Part C: branch filter, RLS, Qdrant payload
    python lab.py leak                                      # Part C: cross-branch leak probes
    python lab.py churn  --engine pg-hnsw --set ef_search=40   # Part D rehearsal: writes + erasure
    python lab.py race   --team t01 --engine pg-hnsw --set ef_search=40   # Part D
    python lab.py leaderboard | plot

Only one ANN index per engine family exists at a time on the Cohere table: `build` replaces it, and
results/state.json remembers what is built so later commands can refuse a mismatch. The banking
tables (tx_paysim, tx_branch) live in the same Postgres but are independent of that state.
"""
from __future__ import annotations

import argparse
import os

os.environ.setdefault("GRPC_VERBOSITY", "ERROR")   # silence gRPC fork-handler info logs
import csv
import json
import time
from pathlib import Path

import numpy as np

from vlab import bank, bench, txstore
from vlab.data import BASE_N, K, customers, exact_topk, load, prepare, recall_at_k
from vlab.engines import VARIANTS, make

RES = Path(__file__).resolve().parent / "results"
RES.mkdir(exist_ok=True)
STATE = RES / "state.json"

# The race is the same for everyone. P99_MAX_MS is calibrated from the reference run
# on the TA machine (see docs); the TA may re-announce it before the session.
# Banking framing: p99 budget comes from the card-authorisation path, freshness from the
# "a transaction must be searchable within 2 s" rule, erasure from data-subject deletion requests.
RACE = {"conc": 16, "duration": 60, "ins_rate": 50, "erase_rate": 4,
        "recall_min": 0.90, "p99_max_ms": 25.0, "insert_lag_p99_max_s": 2.0, "min_write_ratio": 0.95}


# --------------------------------------------------------------------------- helpers
def kv(s: str | None) -> dict:
    return dict(p.split("=", 1) for p in s.split(",")) if s else {}


def fmt(d: dict) -> str:
    return ",".join(f"{k}={v}" for k, v in d.items())


def state() -> dict:
    return json.loads(STATE.read_text()) if STATE.exists() else {}


def save_state(st: dict) -> None:
    STATE.write_text(json.dumps(st, indent=2))


def set_dirty(family: str, dirty: bool) -> None:
    """A run that writes to the index marks it dirty first and clears the mark only after the base set
    is restored. If the run dies in between, the index no longer equals the base set and must be rebuilt."""
    st = state()
    if family in st:
        if dirty:
            st[family]["dirty"] = True
        else:
            st[family].pop("dirty", None)
        save_state(st)


def require_built(engine: str) -> dict:
    fam = make(engine).family
    st = state().get(fam)
    if not st or st["engine"] != engine:
        raise SystemExit(f"Index hiện tại của {fam} là {st and st['engine']}; chạy: python lab.py build --engine {engine}")
    if st.get("dirty"):
        raise SystemExit(f"Index {engine} còn dữ liệu của một lượt churn/race bị dừng giữa chừng hoặc chạy --no-restore, "
                         f"nên recall đo tiếp sẽ sai. Build lại: python lab.py build --engine {engine} "
                         f"--opt '{fmt(st['build'])}'")
    return st


def append_csv(name: str, row: dict) -> None:
    path = RES / name
    new = not path.exists()
    with path.open("a", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(row))
        if new:
            w.writeheader()
        w.writerow(row)


def dump(name: str, obj) -> Path:
    path = RES / f"{name}-{time.strftime('%Y%m%d-%H%M%S')}.json"
    path.write_text(json.dumps(obj, indent=2, default=str))
    return path


def size_mb(stats: dict):
    return stats.get("index_mb", stats.get("disk_mb"))


# --------------------------------------------------------------------------- commands
def cmd_prepare(a):
    print(json.dumps(prepare(), indent=2, default=str))


def cmd_build(a):
    train, _, _ = load()
    eng = make(a.engine)
    opts = kv(a.opt)
    print(f"build {a.engine} {opts or '(mặc định)'} ...", flush=True)
    st = state()
    st.pop(eng.family, None)          # build drops the old index first; forget it before that happens
    save_state(st)
    out = eng.build(train, opts)
    st = state()
    st[eng.family] = {"engine": a.engine, "build": opts, "metrics": out, "ts": time.strftime("%F %T")}
    save_state(st)
    print(json.dumps(out, indent=2))


def cmd_sweep(a):
    st = require_built(a.engine)
    _, test, gt = load()
    key, default_vals = VARIANTS[a.engine][1], VARIANTS[a.engine][2]
    vals = [v for v in a.values.split(",")] if a.values else default_vals
    fixed = kv(a.set)
    print(f"{'param':>14} {'recall@10':>9} {'p50(1c)':>8} {'p99(1c)':>8} {'QPS(c=' + str(a.conc) + ')':>10} {'p99(c)':>8}")
    for v in vals:
        params = {**fixed, key: v}
        found, lat1 = bench.single_pass(a.engine, params, test)
        r = recall_at_k(found, gt)
        s1 = bench.summarize(lat1, 1)
        load_out, _ = bench.run_load(a.engine, params, test, a.conc, a.duration)
        row = {"ts": time.strftime("%F %T"), "engine": a.engine, "build": fmt(st["build"]), "params": fmt(params),
               "key": key, "value": v, "recall": round(r, 4), "p50_1c_ms": s1["p50_ms"], "p99_1c_ms": s1["p99_ms"],
               "conc": a.conc, "qps": load_out["qps"], "p50_ms": load_out["p50_ms"], "p99_ms": load_out["p99_ms"],
               "server_cores": load_out["server_cores"], "errors": load_out["errors"], "size_mb": size_mb(st["metrics"]), "mem_mb": st["metrics"].get("mem_mb"),
               "build_s": st["metrics"]["build_s"]}
        append_csv("sweep.csv", row)
        print(f"{key + '=' + str(v):>14} {r:9.4f} {s1['p50_ms']:8.2f} {s1['p99_ms']:8.2f} {load_out['qps']:10.1f} {load_out['p99_ms']:8.2f}",
              flush=True)


def cmd_ramp(a):
    st = require_built(a.engine)
    _, test, _ = load()
    params = kv(a.set)
    print(f"{'conc':>5} {'QPS':>8} {'mean':>7} {'p50':>7} {'p95':>7} {'p99':>7} {'L=X*R':>6} {'srvCPU':>6} {'thr%':>5}")
    for c in [int(x) for x in a.conc.split(",")]:
        out, _ = bench.run_load(a.engine, params, test, c, a.duration)
        append_csv("ramp.csv", {"ts": time.strftime("%F %T"), "engine": a.engine, "build": fmt(st["build"]),
                                "params": fmt(params), **{k: out[k] for k in
                                ("conc", "qps", "mean_ms", "p50_ms", "p95_ms", "p99_ms", "littles_L",
                                 "server_cores", "throttled_pct", "errors")}})
        print(f"{c:5d} {out['qps']:8.1f} {out['mean_ms']:7.2f} {out['p50_ms']:7.2f} {out['p95_ms']:7.2f} "
              f"{out['p99_ms']:7.2f} {out['littles_L']:6.2f} {out['server_cores']!s:>6} {out['throttled_pct']!s:>5}",
              flush=True)


def _live_gt(train, test, ins_done, del_done):
    live = np.setdiff1d(np.arange(BASE_N), [i for i, _ in del_done])
    live = np.concatenate([live, np.array([i for i, _ in ins_done], dtype=np.int64)])
    rows = exact_topk(np.asarray(train[live]), test)
    return live[rows]


def _restore(eng, train, ins_done, del_done):
    """Return the engine to the base set so the next run starts from the same state."""
    h = eng.connect()
    ins = [i for i, _ in ins_done]
    dels = np.array([i for i, _ in del_done], dtype=np.int64)
    for s in range(0, len(ins), 500):
        eng.delete(h, ins[s:s + 500])
    for s in range(0, len(dels), 500):
        eng.insert(h, dels[s:s + 500], np.asarray(train[dels[s:s + 500]]))
    return eng.maintenance()


def churn_run(engine, params, conc, duration, ins_rate, erase_rate, seed=7):
    eng = make(engine)
    if not hasattr(eng, "container") or eng.container is None:   # in-process read-only engines (faiss-ivfpq)
        raise SystemExit(f"{engine} không hỗ trợ ghi/xoá; churn/race chỉ dùng pg-* hoặc qd-*")
    train, test, _ = load()
    rng = np.random.default_rng(seed)
    n_ins, n_cust = int(ins_rate * duration * 1.2) + 10, int(erase_rate * duration * 1.2) + 10
    insert_ids = np.arange(BASE_N, min(len(train), BASE_N + n_ins))
    groups = customers()
    pick = rng.choice(len(groups), n_cust, replace=False)
    writer = {"insert_vecs": np.asarray(train[insert_ids]), "insert_ids": insert_ids,
              "erase_groups": [groups[i] for i in pick], "ins_rate": ins_rate, "erase_rate": erase_rate}
    before = eng.stats()
    set_dirty(eng.family, True)
    out, raw = bench.run_load(engine, params, test, conc, duration, record=True, writer=writer)
    ins_done, del_done, erased = raw["writer"]
    try:
        after = eng.stats()
        gt_live = _live_gt(train, test, ins_done, del_done)
        found, _ = bench.single_pass(engine, params, test)
        recall = recall_at_k(found, gt_live)
    except BaseException:
        _restore(eng, train, ins_done, del_done)
        set_dirty(eng.family, False)
        raise
    result = {
        "engine": engine, "params": params, "load": out,
        "writes": {"inserted": len(ins_done), "customers_erased": len(erased), "rows_erased": len(del_done),
                   "target_inserts": int(ins_rate * duration), "target_erasures": int(erase_rate * duration),
                   "insert_lag": bench.write_lag(ins_done, ins_rate, raw["start_ns"]),
                   "erasure_lag": bench.write_lag(erased, erase_rate, raw["start_ns"])},
        "ghost_hits": bench.ghost_hits(raw), "recall_after_churn": round(recall, 4), "recall_after_churn_exact": recall,
        "stats_before": before, "stats_after": after, "timeline_p99": bench.timeline(raw),
    }
    return eng, train, ins_done, del_done, test, gt_live, result


def cmd_churn(a):
    st = require_built(a.engine)
    params = kv(a.set)
    eng, train, ins_done, del_done, test, gt_live, res = churn_run(
        a.engine, params, a.conc, a.duration, a.insert_rate, a.erase_rate)
    res["build"] = st["build"]
    try:
        res["maintenance"] = eng.maintenance()
        res["stats_after_maintenance"] = eng.stats()
        found, _ = bench.single_pass(a.engine, params, test)
        res["recall_after_maintenance"] = round(recall_at_k(found, gt_live), 4)
    finally:
        if not a.no_restore:
            res["restore"] = _restore(eng, train, ins_done, del_done)
            set_dirty(eng.family, False)
    print(json.dumps(res, indent=2, default=str))
    print("saved", dump(f"churn-{a.engine}", res))


def cmd_race(a):
    st = require_built(a.engine)
    params = kv(a.set)
    R = RACE
    print(f"RACE {a.team}: {a.engine} {params}, conc={R['conc']}, {R['duration']}s, "
          f"+{R['ins_rate']}/s insert, {R['erase_rate']} customers/s erased", flush=True)
    # Recorded before any write, so an interrupted race still counts as one of the 3 attempts.
    append_csv("race-attempts.csv", {"ts": time.strftime("%F %T"), "team": a.team, "engine": a.engine,
                                     "build": fmt(st["build"]), "params": fmt(params)})
    eng, train, ins_done, del_done, _, _, res = churn_run(
        a.engine, params, R["conc"], R["duration"], R["ins_rate"], R["erase_rate"])
    try:
        w = res["writes"]
        write_ratio = min(w["inserted"] / max(1, w["target_inserts"]), w["customers_erased"] / max(1, w["target_erasures"]))
        lag = w["insert_lag"]["p99_s"]
        lag_exact = w["insert_lag"]["p99_s_exact"]      # checks compare unrounded values; rounding is for display
        checks = {"recall": res["recall_after_churn_exact"] >= R["recall_min"],
                  "p99": res["load"]["p99_ms_exact"] <= R["p99_max_ms"],
                  "no_errors": res["load"]["errors"] == 0,
                  "no_ghosts": res["ghost_hits"] == 0,
                  "fresh": lag_exact is not None and lag_exact <= R["insert_lag_p99_max_s"],
                  "writes_kept_up": write_ratio >= R["min_write_ratio"]}
        met = all(checks.values())
        score = res["load"]["qps"] if met else 0.0
    finally:
        _restore(eng, train, ins_done, del_done)
        set_dirty(eng.family, False)
    row = {"ts": time.strftime("%F %T"), "team": a.team, "engine": a.engine, "build": fmt(st["build"]),
           "params": fmt(params), "qps": res["load"]["qps"], "p99_ms": res["load"]["p99_ms"],
           "recall": res["recall_after_churn"], "ghosts": res["ghost_hits"], "write_ratio": round(write_ratio, 3),
           "mem_mb": res["stats_after"].get("mem_mb"), "size_mb": size_mb(st["metrics"]),
           "slo_met": met, "failed": ",".join(k for k, v in checks.items() if not v), "score": score,
           "insert_lag_p99_s": lag, "erasure_lag_p99_s": w["erasure_lag"]["p99_s"]}
    append_csv("leaderboard.csv", row)
    res.update(team=a.team, build=st["build"], checks=checks, score=score, slo=R)
    dump(f"race-{a.team}-{a.engine}", res)
    print(json.dumps(row, indent=2))


# --------------------------------------------------------------------------- banking parts (B3, C)
def cmd_bank_prepare(a):
    """PaySim CSV -> subset + stats; then the calibrated generator for branch data."""
    if bank.CSV.exists():
        paysim = bank.prepare_paysim()
    elif bank.SUBSET.exists() and bank.STATS.exists():
        paysim = "dùng tập con giảng viên phát sẵn: " + str(bank.SUBSET.relative_to(bank.ROOT))
    else:
        raise SystemExit(f"Thiếu {bank.CSV} (giảng viên) hoặc {bank.SUBSET} + {bank.STATS} (sinh viên)")
    print(json.dumps({"paysim": paysim, "branch": bank.prepare_branch()}, indent=2, default=str))


def _fraud_data():
    """Time split: memory = PaySim rows up to the 70th-percentile step; queries = every later fraud
    plus 5,000 later legit rows. The scaler sees only the memory, so nothing from the future leaks."""
    import pandas as pd

    sub, st = bank.load_paysim()
    cust = pd.factorize(sub["nameOrig"])[0]
    split = int(np.quantile(sub["step"], 0.7))
    mem_i = np.flatnonzero(sub["step"].to_numpy() <= split)
    later = sub["step"].to_numpy() > split
    y = sub["isFraud"].to_numpy()
    rng = np.random.default_rng(0)
    later_legit = np.flatnonzero(later & (y == 0))
    q_i = np.r_[np.flatnonzero(later & (y == 1)), rng.choice(later_legit, 5000, replace=False)]
    mem, qd = sub.iloc[mem_i], sub.iloc[q_i]
    sc = bank.Scaler(bank.features(mem))
    return {"X": sc(bank.features(mem)), "Q": sc(bank.features(qd)), "y_mem": y[mem_i], "y_q": y[q_i],
            "cust": cust[mem_i], "step": mem["step"].to_numpy(), "split": split,
            # each sampled legit query stands for legit_weight (subset sampling) x later_legit/5000 (query sampling) rows
            "w_legit": st["legit_weight"] * len(later_legit) / 5000}


def cmd_fraud(a):
    d = _fraud_data()
    k = a.k
    load_s = txstore.load_table("tx_paysim", d["X"], np.zeros(len(d["X"]), int), d["cust"], d["y_mem"], d["step"])
    _, true_d = bank.exact_l2(d["X"], d["Q"], k)
    if a.index == "none":
        txstore.drop_index("tx_paysim")
        build, runs = {"build_s": 0, "index_mb": 0}, [("exact", ["SET enable_indexscan = off"])]
    else:
        opts = kv(a.opt)
        build = txstore.build_index("tx_paysim", a.index, opts)
        key = "hnsw.ef_search" if a.index == "hnsw" else "ivfflat.probes"
        vals = a.values.split(",") if a.values else (["5", "10", "20", "40", "100"] if a.index == "hnsw"
                                                     else ["1", "2", "4", "8", "32"])
        runs = [(f"{key}={v}", [f"SET {key} = {int(v)}"]) for v in vals]
    print(f"memory={len(d['X'])} rows (step <= {d['split']}), queries={len(d['Q'])} "
          f"({int(d['y_q'].sum())} fraud), k={k}, load_s={load_s}, build={build}")
    print(f"{'setting':>22} {'fill':>5} {'recall':>7} {'catch@1%':>8} {'prec':>6} {'AUC':>6} {'p50ms':>6} {'p99ms':>6}")
    for name, setup in runs:
        r = txstore.knn_labels("tx_paysim", d["Q"], k, setup)
        fill = float((r["labels"] >= 0).mean())
        rec = bank.recall_by_distance([row[np.isfinite(row)].tolist() for row in r["dist"]], true_d, k)
        m = bank.fraud_metrics(bank.knn_fraud_score(r["labels"], r["dist"]), d["y_q"], d["w_legit"])
        ms = r["lat_ns"] / 1e6
        row = {"ts": time.strftime("%F %T"), "index": a.index, "build": a.opt or "", "setting": name, "k": k,
               "fill": round(fill, 4), "recall": round(rec, 4), **{x: m[x] for x in
               ("catch_at_fpr", "precision_true_rate", "roc_auc")}, "p50_ms": round(float(np.percentile(ms, 50)), 3),
               "p99_ms": round(float(np.percentile(ms, 99)), 3), "uses_index": r["uses_index"], **build}
        append_csv("fraud.csv", row)
        print(f"{name:>22} {fill:5.2f} {rec:7.4f} {m['catch_at_fpr']:8.4f} {m['precision_true_rate']:6.3f} "
              f"{m['roc_auc']:6.4f} {row['p50_ms']:6.2f} {row['p99_ms']:6.2f}{'' if r['uses_index'] else '  (no ANN)'}",
              flush=True)


def _branch_data(n_q=300):
    df = bank.load_branch()
    mem, later = df.iloc[:180_000], df.iloc[180_000:]
    sc = bank.Scaler(bank.features(mem))
    rng = np.random.default_rng(0)
    qd = later.iloc[rng.choice(len(later), n_q, replace=False)]
    return mem, sc(bank.features(mem)), sc(bank.features(qd))


def cmd_branch(a):
    mem, X, Q = _branch_data()
    br = mem["branch_id"].to_numpy()
    load_s = txstore.load_table("tx_branch", X, br, mem["customer_id"].to_numpy(), mem["isFraud"].to_numpy(),
                                mem["step"].to_numpy())
    conn = txstore.pg()
    has = conn.execute("SELECT to_regclass('tx_branch_ann') IS NOT NULL").fetchone()[0]
    conn.close()
    build = txstore.build_index("tx_branch", "hnsw", {"m": 16, "ef_construction": 64}) if not has else "kept"
    txstore.setup_rls("tx_branch")
    qd_s = txstore.qd_load("tx_branch", X, br) if "qdrant" in a.modes else None
    picks, share = bank.pick_branches(mem)
    print(f"rows={len(X)}, queries={len(Q)}, k={a.k}, ef={a.ef}, load_s={load_s}, hnsw={build}, qdrant_load_s={qd_s}")
    print(f"{'mode':>18} {'branch(share)':>15} {'fill':>5} {'recall':>7} {'p50ms':>6} {'p99ms':>6} {'leak':>4}  plan")
    for target, b in picks.items():
        _, true_d = bank.exact_l2(X[br == b], Q, a.k)
        for mode in a.modes.split(","):
            r = (txstore.qd_branch_search("tx_branch", b, Q, a.k, a.ef) if mode == "qdrant"
                 else txstore.branch_search("tx_branch", mode, b, Q, a.k, a.ef))
            fill = float(np.mean([len(f) for f in r["found_d"]])) / a.k
            rec = bank.recall_by_distance(r["found_d"], true_d, a.k)
            ms = r["lat_ns"] / 1e6
            node = txstore.plan_node(r["plan"])
            row = {"ts": time.strftime("%F %T"), "mode": mode, "branch": b, "share": round(float(share[b]), 4),
                   "target_share": target, "k": a.k, "ef": a.ef, "fill": round(fill, 3), "recall": round(rec, 4),
                   "p50_ms": round(float(np.percentile(ms, 50)), 3), "p99_ms": round(float(np.percentile(ms, 99)), 3),
                   "foreign_rows": r["foreign_rows"], "plan": node}
            append_csv("branch.csv", row)
            print(f"{mode:>18} {b:>6}({share[b]:.3%}) {fill:5.2f} {rec:7.4f} {row['p50_ms']:6.2f} "
                  f"{row['p99_ms']:6.2f} {r['foreign_rows']:4d}  {node}", flush=True)


def cmd_leak(a):
    mem, X, Q = _branch_data(n_q=1)
    txstore.load_table("tx_branch", X, mem["branch_id"].to_numpy(), mem["customer_id"].to_numpy(),
                       mem["isFraud"].to_numpy(), mem["step"].to_numpy())
    txstore.setup_rls("tx_branch")
    picks, _ = bank.pick_branches(mem)
    rows = txstore.leak_probes("tx_branch", picks[0.01], picks[0.10], Q[0])
    for r in rows:
        print(f"{r['probe']:>52}  visible={r['visible_rows']:>7}  foreign={r['foreign_rows']:>7}  "
              f"{'đúng kỳ vọng' if r['pass'] else 'KHÁC kỳ vọng'}  {r['note']}")
    print("saved", dump("leak", rows))


def cmd_leaderboard(a):
    import pandas as pd

    p = RES / "leaderboard.csv"
    if not p.exists():
        raise SystemExit("Chưa có lượt race nào.")
    # keep_default_na=False: empty build/failed cells stay "" instead of NaN, so rows are not mixed
    df = pd.read_csv(p, keep_default_na=False).sort_values(["score", "qps"], ascending=False)
    best = df.drop_duplicates("team").sort_values("score", ascending=False)   # best full row per team
    cols = ["team", "engine", "build", "params", "qps", "p99_ms", "recall", "ghosts", "insert_lag_p99_s",
            "write_ratio", "failed", "score"]
    print(best[cols].to_string(index=False))


def cmd_plot(a):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import pandas as pd

    if (RES / "sweep.csv").exists():
        df = pd.read_csv(RES / "sweep.csv", keep_default_na=False)   # empty build must not drop rows in groupby
        fig, ax = plt.subplots(figsize=(7, 4.5))
        for (eng, b), g in df.groupby(["engine", "build"]):
            # every measured point as a dot (repeats and knob variants included); the line joins only
            # the Pareto frontier: points that no other point beats on both recall and QPS
            g = g.sort_values(["recall", "qps"], ascending=False)
            front = g[g["qps"] > g["qps"].cummax().shift(fill_value=-1)].sort_values("recall")
            pts = ax.scatter(g["recall"], g["qps"], s=14, alpha=0.45)
            ax.plot(front["recall"], front["qps"], marker="o", c=pts.get_facecolor()[0][:3],
                    label=f"{eng} [{b}]" if b else eng)
        ax.set_xlabel("recall@10"), ax.set_ylabel(f"QPS (closed loop, c={int(df['conc'].iloc[0])})")
        ax.set_yscale("log"), ax.grid(alpha=0.3), ax.legend(fontsize=7)
        ax.axvline(RACE["recall_min"], ls="--", c="grey")
        fig.tight_layout(), fig.savefig(RES / "pareto.png", dpi=150)
        print("saved", RES / "pareto.png")
    if (RES / "ramp.csv").exists():
        df = pd.read_csv(RES / "ramp.csv", keep_default_na=False)
        fig, (a1, a2) = plt.subplots(1, 2, figsize=(10, 4))
        for (eng, p), g in df.groupby(["engine", "params"], sort=False):
            # one line per ramp invocation: a new run starts whenever conc stops increasing
            run = (g["conc"].diff().fillna(-1) <= 0).cumsum()
            for _, r in g.groupby(run):
                thr = " throttled" if r["throttled_pct"].max() > 5 else ""
                lab = f"{eng} {p} ({str(r['ts'].iloc[0])[11:16]}{thr})"
                a1.plot(r["conc"], r["qps"], marker="o", ls=":" if thr else "-", label=lab)
                a2.plot(r["conc"], r["p99_ms"], marker="o", ls=":" if thr else "-", label=lab)
        for ax, yl in ((a1, "QPS"), (a2, "p99 ms")):
            ax.set_xscale("log", base=2), ax.set_xlabel("concurrent clients"), ax.set_ylabel(yl), ax.grid(alpha=0.3)
        a2.axhline(RACE["p99_max_ms"], ls="--", c="grey")
        a1.legend(fontsize=7)
        fig.tight_layout(), fig.savefig(RES / "ramp.png", dpi=150)
        print("saved", RES / "ramp.png")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("prepare")
    p = sub.add_parser("build"); p.add_argument("--engine", required=True); p.add_argument("--opt")
    p = sub.add_parser("sweep"); p.add_argument("--engine", required=True); p.add_argument("--values")
    p.add_argument("--set"); p.add_argument("--conc", type=int, default=8); p.add_argument("--duration", type=float, default=8)
    p = sub.add_parser("ramp"); p.add_argument("--engine", required=True); p.add_argument("--set")
    p.add_argument("--conc", default="1,2,4,8,16,32,64"); p.add_argument("--duration", type=float, default=10)
    p = sub.add_parser("churn"); p.add_argument("--engine", required=True); p.add_argument("--set")
    p.add_argument("--conc", type=int, default=8); p.add_argument("--duration", type=float, default=60)
    p.add_argument("--insert-rate", type=float, default=50); p.add_argument("--erase-rate", type=float, default=4)
    p.add_argument("--no-restore", action="store_true")
    p = sub.add_parser("race"); p.add_argument("--team", required=True); p.add_argument("--engine", required=True)
    p.add_argument("--set")
    sub.add_parser("bank-prepare")
    p = sub.add_parser("fraud"); p.add_argument("--index", choices=["hnsw", "ivfflat", "none"], default="hnsw")
    p.add_argument("--opt", help="m=16,ef_construction=64 | lists=300"); p.add_argument("--values")
    p.add_argument("--k", type=int, default=10)
    p = sub.add_parser("branch"); p.add_argument("--k", type=int, default=10); p.add_argument("--ef", type=int, default=40)
    p.add_argument("--modes", default="post-filter,iterative-strict,iterative-relaxed,exact-btree,rls,rls-iterative,qdrant")
    sub.add_parser("leak")
    sub.add_parser("leaderboard")
    sub.add_parser("plot")
    a = ap.parse_args()
    globals()[f"cmd_{a.cmd.replace('-', '_')}"](a)


if __name__ == "__main__":
    main()
