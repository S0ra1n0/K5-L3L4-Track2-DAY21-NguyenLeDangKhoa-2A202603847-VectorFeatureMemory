"""Dataset preparation and exact ground truth.

Corpus: VectorDBBench "Cohere 100K" (768-d embeddings, cosine). The first
BASE_N rows are loaded into every engine; the last HOLDOUT rows are never
loaded up front and are used as the insert stream in `churn` and `race`.
Vectors are L2-normalised once here, so cosine ranking == inner-product ranking
and every engine sees the same bytes.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
NPY = ROOT / "data" / "npy"
DIM = 768
BASE_N = 95_000          # rows loaded before any experiment
K = 10                   # recall@10 everywhere


def _read_parquet(name: str, col: str) -> tuple[np.ndarray, np.ndarray]:
    import pyarrow.parquet as pq

    t = pq.read_table(RAW / f"{name}.parquet")
    ids = t.column("id").to_numpy()
    flat = t.column(col).combine_chunks().values.to_numpy(zero_copy_only=False)
    order = np.argsort(ids, kind="stable")           # shuffle_train is stored shuffled
    return ids[order], flat.reshape(len(ids), -1)[order]


def exact_topk(corpus: np.ndarray, queries: np.ndarray, k: int = K, chunk: int = 200) -> np.ndarray:
    """Brute-force top-k by inner product (unit vectors -> cosine). Returns row indices."""
    out = np.empty((len(queries), k), dtype=np.int64)
    for s in range(0, len(queries), chunk):
        sims = queries[s:s + chunk] @ corpus.T
        idx = np.argpartition(-sims, k, axis=1)[:, :k]
        order = np.argsort(-np.take_along_axis(sims, idx, axis=1), axis=1)
        out[s:s + chunk] = np.take_along_axis(idx, order, axis=1)
    return out


def prepare() -> dict:
    """parquet -> normalised .npy, verify our brute force against the published neighbours."""
    NPY.mkdir(parents=True, exist_ok=True)
    ids, train = _read_parquet("shuffle_train", "emb")
    qids, test = _read_parquet("test", "emb")
    nids, neigh = _read_parquet("neighbors", "neighbors_id")
    assert train.shape[1] == DIM and np.array_equal(ids, np.arange(len(ids))), "ids must be 0..N-1"
    assert np.array_equal(qids, nids), "test and neighbors must be aligned"

    train = train.astype(np.float32)
    test = test.astype(np.float32)
    train /= np.linalg.norm(train, axis=1, keepdims=True)
    test /= np.linalg.norm(test, axis=1, keepdims=True)

    # Trust, but verify: the published top-k must match our exact search on the full 100K.
    ours = exact_topk(train, test)
    agree = float(np.mean([len(set(a) & set(b[:K])) / K for a, b in zip(ours, neigh)]))

    np.save(NPY / "train.npy", train)
    np.save(NPY / "test.npy", test)
    np.save(NPY / "gt_base.npy", exact_topk(train[:BASE_N], test))
    return {"train": train.shape, "test": test.shape, "published_gt_agreement@10": round(agree, 4)}


def load() -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Return (train, test, gt_base). gt_base indexes rows 0..BASE_N-1 (= point ids)."""
    if not (NPY / "train.npy").exists():
        raise SystemExit("Chạy trước: python lab.py prepare")
    return (np.load(NPY / "train.npy", mmap_mode="r"), np.load(NPY / "test.npy"),
            np.load(NPY / "gt_base.npy"))


def recall_at_k(found: list[list[int]], truth: np.ndarray, k: int = K) -> float:
    """Mean recall@k. A query that returns fewer than k ids counts the gap as misses."""
    return float(np.mean([len(set(f[:k]) & set(t[:k].tolist())) / k for f, t in zip(found, truth)]))


def customers(seed: int = 21) -> list[np.ndarray]:
    """Lineage table for the race: which base vector ids belong to which customer.

    The Cohere vectors are not transactions; customers are a deterministic grouping of base ids
    (sizes ~ Geometric(0.35) on {1,2,...}, mean ~2.9 rows, like the generator in bank.py). An erasure request
    must remove every row of a customer, so the writer needs this map, as a bank's system of
    record would keep it next to the vector store."""
    rng = np.random.default_rng(seed)
    perm = rng.permutation(BASE_N)
    sizes = rng.geometric(0.35, BASE_N)
    cut = np.cumsum(sizes)
    cut = cut[cut < BASE_N]
    return np.split(perm, cut)
