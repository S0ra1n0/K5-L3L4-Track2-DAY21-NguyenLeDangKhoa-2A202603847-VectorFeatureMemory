"""Closed-loop load generator and writer.

Closed loop: each of `conc` clients sends one query, waits for the answer, sends the next.
So throughput X and mean latency R obey Little's law, conc = X * R. Clients are spread
over processes (the GIL would otherwise cap the generator) with threads inside each.
All timestamps are time.time_ns() so results from different processes can be joined.
"""
from __future__ import annotations

import math
import os
import threading
import time
from concurrent.futures import ProcessPoolExecutor
from multiprocessing import get_context

import numpy as np

from .engines import cgroup_cpu, cpu_delta, make

MAX_PROCS = max(1, min(4, (os.cpu_count() or 4) // 2))


def _client_loop(variant, params, queries, k, start_ns, end_ns, seed, record, out, errs):
    eng = make(variant)
    try:
        h = eng.connect()
        eng.apply_search(h, params)
    except Exception as e:              # a client that never ran is an error, not a smaller race
        errs.append("client init: " + repr(e)[:180])
        return
    if time.time_ns() > start_ns:       # missed the start of the window: the run did not have `conc` clients
        errs.append("client ready after the measurement window started")
    rng = np.random.default_rng(seed)
    lat, starts, qidx, res = [], [], [], []
    while time.time_ns() < start_ns:
        time.sleep(0.001)
    while (t0 := time.time_ns()) < end_ns:
        i = int(rng.integers(len(queries)))
        try:
            ids = eng.search(h, queries[i], k)
        except Exception as e:          # keep going; an error is a failed request, not a crash
            errs.append(repr(e)[:200])
            continue
        lat.append(time.time_ns() - t0)
        starts.append(t0)
        qidx.append(i)
        if record:
            res.append((ids + [-1] * k)[:k])
    out.append((lat, starts, qidx, res))


def _proc_main(variant, params, queries, k, start_ns, end_ns, threads, seed, record):
    out, errs = [], []
    ts = [threading.Thread(target=_client_loop,
                           args=(variant, params, queries, k, start_ns, end_ns, seed * 1000 + t, record, out, errs))
          for t in range(threads)]
    for t in ts:
        t.start()
    for t in ts:
        t.join()
    lat = np.array([x for o in out for x in o[0]], dtype=np.int64)
    starts = np.array([x for o in out for x in o[1]], dtype=np.int64)
    qidx = np.array([x for o in out for x in o[2]], dtype=np.int32)
    res = np.array([x for o in out for x in o[3]], dtype=np.int64).reshape(-1, k) if record else None
    return lat, starts, qidx, res, errs


def _writer(variant, insert_vecs, insert_ids, erase_groups, ins_rate, erase_rate, start_ns, end_ns):
    """Insert new rows and erase whole customers at fixed rates.
    What is due comes from the wall clock, and every 100 ms tick writes everything due in one call,
    so a slow call is caught up by a larger batch instead of falling behind for good.
    `erase_groups` is a list of id arrays, one per customer (the lineage table). Returns
    (inserted, deleted, erased): (id, commit_ns) per inserted/deleted row, (customer, commit_ns) per erasure."""
    eng = make(variant)
    h = eng.connect()
    tick, cap, cap_c = 0.1, 1000, 100   # caps keep one catch-up call bounded
    ins_done, del_done, erased = [], [], []
    while time.time_ns() < start_ns:
        time.sleep(0.001)
    nxt = start_ns
    while (now := time.time_ns()) < end_ns:
        el = (now - start_ns) / 1e9
        due_i = min(len(insert_ids), int(ins_rate * el))
        due_e = min(len(erase_groups), int(erase_rate * el))
        if due_i > len(ins_done):
            lo = len(ins_done)
            batch = insert_ids[lo: min(due_i, lo + cap)]
            eng.insert(h, batch, insert_vecs[lo: lo + len(batch)])
            t = time.time_ns()
            ins_done += [(int(i), t) for i in batch]
        if due_e > len(erased):
            lo = len(erased)
            groups = list(range(lo, min(due_e, lo + cap_c)))
            ids = np.concatenate([erase_groups[g] for g in groups])
            eng.delete(h, ids)          # one statement: a customer is erased entirely or not at all
            t = time.time_ns()
            del_done += [(int(i), t) for i in ids]
            erased += [(g, t) for g in groups]
        nxt += int(tick * 1e9)
        time.sleep(max(0.0, (nxt - time.time_ns()) / 1e9))
    return ins_done, del_done, erased


def write_lag(done: list, rate: float, start_ns: int) -> dict:
    """Seconds between when each row was due (k-th row at (k+1)/rate) and when its commit returned."""
    if not done:
        return {"p50_s": None, "p99_s": None, "max_s": None, "p99_s_exact": None}
    k = np.arange(1, len(done) + 1)
    lag = (np.array([t for _, t in done]) - start_ns) / 1e9 - k / rate
    p99 = float(np.percentile(lag, 99))
    return {"p50_s": round(float(np.percentile(lag, 50)), 3), "p99_s": round(p99, 3),
            "max_s": round(float(lag.max()), 3), "p99_s_exact": p99}


def run_load(variant, params, queries, conc, duration, k=10, record=False, writer=None, warm=3.0):
    """Run `conc` closed-loop clients for `duration` s. `writer` = dict for _writer, optional."""
    procs = min(conc, MAX_PROCS)
    per = [conc // procs + (1 if p < conc % procs else 0) for p in range(procs)]
    start_ns = time.time_ns() + int(warm * 1e9)       # leave time to open connections
    end_ns = start_ns + int(duration * 1e9)
    ctx = get_context("spawn")
    cpu = {}

    def _sample():                       # read server cgroup counters at the window edges only
        container = make(variant).container
        time.sleep(max(0.0, (start_ns - time.time_ns()) / 1e9))
        cpu["a"] = cgroup_cpu(container)
        time.sleep(max(0.0, (end_ns - time.time_ns()) / 1e9))
        cpu["b"] = cgroup_cpu(container)

    sampler = threading.Thread(target=_sample, daemon=True)
    sampler.start()
    with ProcessPoolExecutor(max_workers=procs + (1 if writer else 0), mp_context=ctx) as ex:
        futs = [ex.submit(_proc_main, variant, params, queries, k, start_ns, end_ns, per[p], p + 1, record)
                for p in range(procs)]
        wf = ex.submit(_writer, variant, writer["insert_vecs"], writer["insert_ids"], writer["erase_groups"],
                       writer["ins_rate"], writer["erase_rate"], start_ns, end_ns) if writer else None
        parts = [f.result() for f in futs]
        wres = wf.result() if wf else None
    sampler.join(timeout=60)
    lat = np.concatenate([p[0] for p in parts])
    starts = np.concatenate([p[1] for p in parts])
    qidx = np.concatenate([p[2] for p in parts])
    res = np.concatenate([p[3] for p in parts]) if record else None
    errs = [e for p in parts for e in p[4]]
    out = summarize(lat, duration)
    out["p99_ms_exact"] = float(np.percentile(lat / 1e6, 99)) if len(lat) else math.nan   # SLO checks use this
    out.update(conc=conc, errors=len(errs), error_sample=errs[:3])
    out["littles_L"] = round(out["qps"] * out["mean_ms"] / 1000, 2)   # should be close to conc
    out.update(cpu_delta(cpu.get("a"), cpu.get("b"), duration))
    return out, {"lat": lat, "starts": starts, "qidx": qidx, "res": res, "writer": wres, "start_ns": start_ns}


def summarize(lat_ns: np.ndarray, duration: float) -> dict:
    if len(lat_ns) == 0:
        return {"n": 0, "qps": 0.0, "mean_ms": math.nan, "p50_ms": math.nan, "p95_ms": math.nan, "p99_ms": math.nan}
    ms = lat_ns / 1e6
    return {"n": int(len(ms)), "qps": round(len(ms) / duration, 1), "mean_ms": round(float(ms.mean()), 2),
            "p50_ms": round(float(np.percentile(ms, 50)), 2), "p95_ms": round(float(np.percentile(ms, 95)), 2),
            "p99_ms": round(float(np.percentile(ms, 99)), 2)}


def single_pass(variant, params, queries, k=10):
    """One client, every query once, in order: recall input + unloaded latency."""
    eng = make(variant)
    h = eng.connect()
    eng.apply_search(h, params)
    for q in queries[:20]:                   # warm caches and prepared statements
        eng.search(h, q, k)
    found, lat = [], []
    for q in queries:
        t0 = time.time_ns()
        found.append(eng.search(h, q, k))
        lat.append(time.time_ns() - t0)
    return found, np.array(lat, dtype=np.int64)


def timeline(raw: dict, window_s: float = 5.0) -> list[dict]:
    """p99 per window: shows whether writes, merges or vacuum hurt tail latency over time."""
    rel = (raw["starts"] - raw["start_ns"]) / 1e9
    rows = []
    for w0 in np.arange(0, rel.max() + 1e-9, window_s):
        sel = raw["lat"][(rel >= w0) & (rel < w0 + window_s)]
        if len(sel):
            rows.append({"t_s": float(w0), **summarize(sel, window_s)})
    return rows


def ghost_hits(raw: dict) -> int:
    """Results that contain an id whose DELETE had already committed before the query started."""
    if not raw["writer"] or raw["res"] is None:
        return 0
    deleted = dict(raw["writer"][1])
    if not deleted:
        return 0
    n = 0
    for row, t0 in zip(raw["res"], raw["starts"]):
        for i in row:
            c = deleted.get(int(i))
            if c is not None and c < t0:
                n += 1
    return n
