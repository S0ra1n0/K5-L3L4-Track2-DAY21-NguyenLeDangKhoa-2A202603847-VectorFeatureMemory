"""Banking data for Lab 21: the PaySim subset, a calibrated generator, transaction features, fraud metrics.

Three data tiers, each used where it is honest:
  C  PaySim (Lopez-Rojas et al., CC-BY-SA-4.0): simulated mobile-money log calibrated on a real
     operator's data. Only TRANSFER and CASH_OUT carry fraud, so the subset keeps those two types,
     every fraud row, and a uniform sample of legit rows. Legit rows carry a weight so precision
     can be reported at the true base rate. Used for the business metric (catch rate vs recall).
  B  `generate()`: a seeded generator calibrated on C (type mix, fraud rate, amount distribution,
     step drift) that adds what PaySim lacks: repeat customers, a home branch per customer, and a
     velocity feature. Used for branch filtering and row-level security (Part C).
  A  Cohere 100K (data.py): not transactions. A 768-d difficulty proxy for index tuning and the race.
"""
from __future__ import annotations

import json

import numpy as np
import pandas as pd

from .data import K, ROOT

PAYSIM_DIR = ROOT / "data" / "paysim"
CSV = PAYSIM_DIR / "paysim.csv"
SUBSET = PAYSIM_DIR / "paysim-tx-100k.parquet"
STATS = PAYSIM_DIR / "paysim-stats.json"
BANK_DIR = ROOT / "data" / "bank"
BRANCH_TX = BANK_DIR / "tx-branch.parquet"

MONEY = ["amount", "oldbalanceOrg", "newbalanceOrig", "oldbalanceDest", "newbalanceDest"]
# Pre-authorisation features only: what the card/transfer switch knows when the request arrives.
# Post-transaction balances (newbalance*) and the balance-error terms derived from them are left out:
# in PaySim they reproduce the simulator's fraud rule almost exactly (exact kNN reaches catch=1.0, AUC=1.0),
# and a real authoriser does not see them before it answers.
FEATURES = ["is_transfer", "log_amount", "log_old_orig", "log_amount_ratio", "drains_account",
            "log_old_dest", "dest_empty", "hour_sin", "hour_cos", "log_velocity_24h"]
DIM_TX = len(FEATURES)
N_BRANCH = 100        # Zipf(1.0) over 100 branches: largest ~19%, branch 1 ~10%, tail ~0.2%


# --------------------------------------------------------------------------- C: PaySim subset
def prepare_paysim(n: int = 100_000, seed: int = 21) -> dict:
    """paysim.csv -> TRANSFER+CASH_OUT subset (all fraud + sampled legit) and reference statistics."""
    usecols = ["step", "type", "nameOrig", "isFraud", *MONEY]
    df = pd.read_csv(CSV, usecols=usecols, dtype={"step": "int16", "isFraud": "int8", "type": "category",
                                                  "nameOrig": "string", **{c: "float64" for c in MONEY}})
    n_all, fraud_all = len(df), int(df["isFraud"].sum())
    df = df[df["type"].isin(["TRANSFER", "CASH_OUT"])].copy()
    df["type"] = df["type"].astype(str)
    fraud, legit = df[df["isFraud"] == 1], df[df["isFraud"] == 0]
    sample = legit.sample(n - len(fraud), random_state=seed)
    sub = pd.concat([fraud, sample]).sort_values(["step", "nameOrig"], kind="stable").reset_index(drop=True)
    sub["weight"] = np.where(sub["isFraud"] == 1, 1.0, len(legit) / len(sample))
    sub["tx_id"] = np.arange(len(sub), dtype=np.int64)
    sub.to_parquet(SUBSET, index=False)

    week = df["step"] // 168
    stats = {
        "source": "PaySim (Lopez-Rojas, Elmir, Axelsson 2016), CC-BY-SA-4.0, HF mirror kohdified/synthetic-financial-data",
        "rows_all_types": n_all, "fraud_all_types": fraud_all,
        "rows_transfer_cashout": len(df), "fraud_transfer_cashout": len(fraud),
        "fraud_rate": round(len(fraud) / len(df), 5),
        "transfer_share": round(float((df["type"] == "TRANSFER").mean()), 4),
        "fraud_by_type": {t: int(v) for t, v in fraud["type"].value_counts().items()},
        "fraud_rate_by_week": {int(w): round(float(r), 5) for w, r in df.groupby(week)["isFraud"].mean().items()},
        "subset_rows": len(sub), "subset_fraud": int(sub["isFraud"].sum()),
        "legit_weight": round(len(legit) / len(sample), 3),
        "subset_seed": seed,
    }
    STATS.write_bytes(json.dumps(stats, indent=2).encode("utf-8"))   # LF on every OS, so the checksum holds
    return stats


def load_paysim() -> tuple[pd.DataFrame, dict]:
    if not SUBSET.exists():
        raise SystemExit("Chạy trước: python lab.py bank-prepare")
    return pd.read_parquet(SUBSET), json.loads(STATS.read_text())


# --------------------------------------------------------------------------- features
def features(df: pd.DataFrame) -> np.ndarray:
    """Engineered, explainable pre-authorisation features (no learned embedding)."""
    a, ob, od = df["amount"].to_numpy(), df["oldbalanceOrg"].to_numpy(), df["oldbalanceDest"].to_numpy()
    hour = (df["step"].to_numpy() % 24) * (2 * np.pi / 24)
    vel = df["velocity_24h"].to_numpy() if "velocity_24h" in df else np.zeros(len(df))
    cols = [(df["type"].to_numpy() == "TRANSFER").astype(float), np.log1p(a), np.log1p(ob),
            np.log1p(a / (ob + 1.0)), (a >= ob).astype(float), np.log1p(od), (od == 0).astype(float),
            np.sin(hour), np.cos(hour), np.log1p(vel)]
    return np.stack(cols, axis=1).astype(np.float64)


class Scaler:
    """z-score fitted on the memory (past) rows only, so queries never leak into the scaling."""

    def __init__(self, X: np.ndarray):
        self.mu, self.sd = X.mean(0), X.std(0) + 1e-9

    def __call__(self, X: np.ndarray) -> np.ndarray:
        return ((X - self.mu) / self.sd).astype(np.float32)


# --------------------------------------------------------------------------- B: calibrated generator
def generate(n: int = 200_000, seed: int = 7, fraud_rate: float | None = None) -> pd.DataFrame:
    """Transactions resampled from PaySim templates, with customers, branches and velocity.

    Calibration: each row copies a PaySim template of the same label and scales all five money
    columns by one log-normal factor, so the template's pattern (account drained, balance errors,
    amount/balance ratio) is kept while amounts vary. Template steps carry PaySim's hourly volume
    and fraud-rate drift. Fraud arrives as account-takeover episodes: 2-4 rows of one customer within
    3 steps. Legit customers make 1 + Geometric(0.35) transactions at independent steps.
    Every customer has one home branch drawn from Zipf(1.0) over N_BRANCH branches."""
    sub, stats = load_paysim()
    rng = np.random.default_rng(seed)
    rate = stats["fraud_rate"] if fraud_rate is None else fraud_rate
    legit_t, fraud_t = sub[sub["isFraud"] == 0], sub[sub["isFraud"] == 1]

    def customers(target_rows, size_fn):
        sizes, total = [], 0
        while total < target_rows:
            s = size_fn()
            sizes.append(s)
            total += s
        return np.array(sizes)

    fraud_sizes = customers(int(round(n * rate)), lambda: int(rng.integers(2, 5)))
    legit_sizes = customers(n - int(fraud_sizes.sum()), lambda: int(rng.geometric(0.35)))
    n_cust = len(fraud_sizes) + len(legit_sizes)
    zipf = 1.0 / np.arange(1, N_BRANCH + 1)
    home = rng.choice(N_BRANCH, n_cust, p=zipf / zipf.sum())

    parts = []
    for label, sizes, tpl, cust0 in ((1, fraud_sizes, fraud_t, 0), (0, legit_sizes, legit_t, len(fraud_sizes))):
        cust = np.repeat(np.arange(cust0, cust0 + len(sizes)), sizes)
        rows = tpl.iloc[rng.integers(0, len(tpl), len(cust))].reset_index(drop=True)
        f = np.exp(rng.normal(0.0, 0.15, len(cust)))
        for c in MONEY:
            rows[c] = rows[c].to_numpy() * f
        if label == 1:          # an episode: later rows follow the first within 0-2 steps
            first = np.repeat(rows["step"].to_numpy()[np.r_[0, np.cumsum(sizes)[:-1]]], sizes)
            rows["step"] = np.minimum(first + rng.integers(0, 3, len(cust)), 743)
        rows["customer_id"] = cust
        parts.append(rows)
    df = pd.concat(parts, ignore_index=True)
    df["branch_id"] = home[df["customer_id"].to_numpy()]
    df = df.sort_values(["step", "customer_id"], kind="stable").reset_index(drop=True)

    # velocity: the same customer's transactions in the previous 24 steps (strictly earlier)
    key = df["customer_id"].to_numpy() * 1000 + df["step"].to_numpy()
    srt = np.sort(key)
    lo = df["customer_id"].to_numpy() * 1000 + np.maximum(df["step"].to_numpy() - 24, 0)
    df["velocity_24h"] = np.searchsorted(srt, key, "left") - np.searchsorted(srt, lo, "left")
    df["tx_id"] = np.arange(len(df), dtype=np.int64)
    return df[["tx_id", "step", "type", "customer_id", "branch_id", "isFraud", "velocity_24h", *MONEY]]


def _ks(a: np.ndarray, b: np.ndarray) -> float:
    """Two-sample Kolmogorov-Smirnov statistic (max CDF gap)."""
    grid = np.sort(np.concatenate([a, b]))
    return float(np.max(np.abs(np.searchsorted(np.sort(a), grid, "right") / len(a)
                               - np.searchsorted(np.sort(b), grid, "right") / len(b))))


def fidelity(gen: pd.DataFrame) -> dict:
    """How close the generator is to PaySim on what it was calibrated for. Not a realism claim."""
    sub, stats = load_paysim()
    out = {"fraud_rate": {"paysim": stats["fraud_rate"], "generated": round(float(gen["isFraud"].mean()), 5)},
           "transfer_share": {"paysim": stats["transfer_share"],
                              "generated": round(float((gen["type"] == "TRANSFER").mean()), 4)}}
    for lab, name in ((0, "legit"), (1, "fraud")):
        a = np.log1p(sub.loc[sub["isFraud"] == lab, "amount"].to_numpy())
        b = np.log1p(gen.loc[gen["isFraud"] == lab, "amount"].to_numpy())
        out[f"ks_log_amount_{name}"] = round(_ks(a, b), 4)
        dr = lambda d: float(((d["newbalanceOrig"] == 0) & (d["oldbalanceOrg"] > 0))[d["isFraud"] == lab].mean())
        out[f"drained_share_{name}"] = {"paysim": round(dr(sub), 4), "generated": round(dr(gen), 4)}
    sizes = gen.groupby("customer_id").size()
    share = gen["branch_id"].value_counts(normalize=True)
    out["customers"] = int(len(sizes))
    out["rows_per_customer_mean"] = round(float(sizes.mean()), 2)
    out["branch_share_max_min"] = [round(float(share.max()), 4), round(float(share.min()), 5)]
    return out


def prepare_branch(n: int = 200_000, seed: int = 7) -> dict:
    BANK_DIR.mkdir(parents=True, exist_ok=True)
    gen = generate(n, seed)
    gen.to_parquet(BRANCH_TX, index=False)
    return {"rows": len(gen), "path": str(BRANCH_TX.relative_to(ROOT)), "fidelity": fidelity(gen)}


def load_branch() -> pd.DataFrame:
    if not BRANCH_TX.exists():
        raise SystemExit("Chạy trước: python lab.py bank-prepare")
    return pd.read_parquet(BRANCH_TX)


def pick_branches(df: pd.DataFrame, targets=(0.10, 0.01, 0.002)) -> dict:
    """Branch ids whose share of rows is closest to each target share."""
    share = df["branch_id"].value_counts(normalize=True)
    return {t: int((share - t).abs().idxmin()) for t in targets}, share


# --------------------------------------------------------------------------- exact search + metrics
def exact_l2(X: np.ndarray, Q: np.ndarray, k: int = K, chunk: int = 512):
    """Exact top-k by L2 distance. Returns (row indices, distances)."""
    xx = (X.astype(np.float64) ** 2).sum(1)
    idx = np.empty((len(Q), k), dtype=np.int64)
    dist = np.empty((len(Q), k))
    for s in range(0, len(Q), chunk):
        q = Q[s:s + chunk].astype(np.float64)
        d2 = np.maximum((q ** 2).sum(1)[:, None] + xx[None, :] - 2 * q @ X.T.astype(np.float64), 0)
        kk = min(k, X.shape[0])
        part = np.argpartition(d2, kk - 1, axis=1)[:, :kk]
        order = np.argsort(np.take_along_axis(d2, part, 1), axis=1)
        idx[s:s + chunk, :kk] = np.take_along_axis(part, order, 1)
        dist[s:s + chunk, :kk] = np.sqrt(np.take_along_axis(d2, idx[s:s + chunk, :kk], 1))
    return idx, dist


def recall_by_distance(found_d: list[list[float]], true_d: np.ndarray, k: int = K) -> float:
    """Tie-aware recall@k: a returned row counts if it is no farther than the k-th true neighbour.
    Tabular features have many exact ties, so id-based recall would punish a correct answer."""
    hits = [sum(1 for d in f[:k] if d <= t[k - 1] * (1 + 1e-5) + 1e-6) / k for f, t in zip(found_d, true_d)]
    return float(np.mean(hits))


def knn_fraud_score(labels: np.ndarray, dist: np.ndarray) -> np.ndarray:
    """Inverse-distance weighted share of fraud among the returned neighbours (-1 label = missing)."""
    w = np.where(labels >= 0, 1.0 / (dist + 1e-3), 0.0)
    return (w * (labels == 1)).sum(1) / np.maximum(w.sum(1), 1e-12)


def fraud_metrics(score: np.ndarray, y: np.ndarray, w_legit: float, fpr: float = 0.01) -> dict:
    """Catch rate at a fixed false-positive budget (invariant to class sampling) and precision at the
    true base rate (legit rows re-weighted). A bank sets the alert budget from analyst capacity."""
    legit, fraud = score[y == 0], score[y == 1]
    thr = np.quantile(legit, 1 - fpr)
    tp, fp = float((fraud > thr).sum()), float((legit > thr).sum())
    order = np.argsort(np.concatenate([legit, fraud]), kind="stable")
    ranks = np.empty(len(order))
    ranks[order] = np.arange(1, len(order) + 1)
    allv = np.concatenate([legit, fraud])
    # average ranks over ties (Mann-Whitney AUC)
    uniq, inv = np.unique(allv, return_inverse=True)
    ranks = (np.bincount(inv, ranks) / np.bincount(inv))[inv]
    auc = (ranks[len(legit):].sum() - len(fraud) * (len(fraud) + 1) / 2) / (len(fraud) * len(legit))
    return {"catch_at_fpr": round(tp / len(fraud), 4), "fpr_budget": fpr, "threshold": round(float(thr), 4),
            "precision_true_rate": round(tp / max(1e-9, tp + fp * w_legit), 4), "roc_auc": round(float(auc), 4),
            "fraud_hit_at_k": round(float((fraud > 0).mean()), 4)}
