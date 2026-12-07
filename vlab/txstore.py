"""Transaction vector stores for Part B3 (fraud business metric) and Part C (branch isolation).

Tables (Postgres, pgvector, L2 distance on z-scored engineered features from bank.features):
  tx_paysim  PaySim memory rows (before the time split), used by `lab.py fraud`.
  tx_branch  generator rows with customer_id and branch_id, used by `lab.py branch` and `lab.py leak`.

Row-level security on tx_branch: role `analyst` (NOBYPASSRLS) sees only the branch named by the
transaction-local setting app.branch_id. Role `etl_job` has BYPASSRLS. The policy is fail-closed:
no setting -> no rows. The lab user `postgres` is a superuser and bypasses RLS even with FORCE,
which is why every RLS query here runs under SET LOCAL ROLE analyst.
"""
from __future__ import annotations

import time

import numpy as np

from .engines import PG_DSN, QD_GRPC, QD_HOST

POLICY = "branch_id = nullif(current_setting('app.branch_id', true), '')::int"


def pg():
    import psycopg
    from pgvector.psycopg import register_vector

    conn = psycopg.connect(PG_DSN, autocommit=True)
    conn.execute("CREATE EXTENSION IF NOT EXISTS vector")
    register_vector(conn)
    return conn


# --------------------------------------------------------------------------- load + index
def load_table(table: str, X: np.ndarray, branch: np.ndarray, customer: np.ndarray, fraud: np.ndarray,
               step: np.ndarray) -> float:
    """(Re)create `table` and bulk-load it with binary COPY. Skips the load if the row count matches."""
    conn = pg()
    exists = conn.execute("SELECT to_regclass(%s) IS NOT NULL", (table,)).fetchone()[0]
    if exists and conn.execute(f"SELECT count(*) FROM {table}").fetchone()[0] == len(X):
        conn.close()
        return 0.0
    t0 = time.perf_counter()
    conn.execute(f"DROP TABLE IF EXISTS {table} CASCADE")
    conn.execute(f"""CREATE TABLE {table} (id bigint PRIMARY KEY, branch_id int NOT NULL,
                     customer_id bigint NOT NULL, is_fraud boolean NOT NULL, step int NOT NULL,
                     emb vector({X.shape[1]}) NOT NULL)""")
    with conn.cursor() as cur, cur.copy(f"COPY {table} FROM STDIN WITH (FORMAT BINARY)") as cp:
        cp.set_types(["int8", "int4", "int8", "bool", "int4", "vector"])
        for i in range(len(X)):
            cp.write_row((i, int(branch[i]), int(customer[i]), bool(fraud[i]), int(step[i]), X[i]))
    conn.execute(f"CREATE INDEX {table}_branch ON {table} (branch_id)")
    conn.execute(f"CREATE INDEX {table}_customer ON {table} (customer_id)")
    conn.execute(f"VACUUM ANALYZE {table}")
    conn.close()
    return round(time.perf_counter() - t0, 1)


def build_index(table: str, kind: str, opts: dict) -> dict:
    """One ANN index per table: kind = hnsw (m, ef_construction) or ivfflat (lists)."""
    conn = pg()
    conn.execute(f"DROP INDEX IF EXISTS {table}_ann")
    if kind == "hnsw":
        ddl = (f"CREATE INDEX {table}_ann ON {table} USING hnsw (emb vector_l2_ops) "
               f"WITH (m = {int(opts.get('m', 16))}, ef_construction = {int(opts.get('ef_construction', 64))})")
    elif kind == "ivfflat":
        ddl = f"CREATE INDEX {table}_ann ON {table} USING ivfflat (emb vector_l2_ops) WITH (lists = {int(opts['lists'])})"
    else:
        raise ValueError(kind)
    t0 = time.perf_counter()
    conn.execute(ddl)
    out = {"build_s": round(time.perf_counter() - t0, 2),
           "index_mb": round(conn.execute("SELECT pg_relation_size(%s)", (f"{table}_ann",)).fetchone()[0] / 2**20, 1)}
    conn.close()
    return out


def drop_index(table: str) -> None:
    conn = pg()
    conn.execute(f"DROP INDEX IF EXISTS {table}_ann")
    conn.close()


# --------------------------------------------------------------------------- fraud lookup (Part B3)
def knn_labels(table: str, Q: np.ndarray, k: int, setup: list[str]) -> dict:
    """One client, every query once. Returns neighbour labels, distances, latency.
    `setup` = SET statements for this run (ef_search, probes, or forcing an exact scan)."""
    conn = pg()
    for s in setup:
        conn.execute(s)
    sql = (f"SELECT is_fraud, emb <-> %(q)s AS d FROM {table} ORDER BY emb <-> %(q)s LIMIT %(k)s")
    for q in Q[:20]:
        conn.execute(sql, {"q": q, "k": k}, prepare=True, binary=True).fetchall()
    labels = np.full((len(Q), k), -1, dtype=np.int8)
    dist = np.full((len(Q), k), np.inf)
    lat = np.empty(len(Q), dtype=np.int64)
    for i, q in enumerate(Q):
        t0 = time.perf_counter_ns()
        rows = conn.execute(sql, {"q": q, "k": k}, prepare=True, binary=True).fetchall()
        lat[i] = time.perf_counter_ns() - t0
        for j, (f, d) in enumerate(rows):
            labels[i, j], dist[i, j] = int(f), d
    plan = "\n".join(r[0] for r in conn.execute("EXPLAIN " + sql.replace("%(k)s", str(k)), {"q": Q[0]}).fetchall())
    conn.close()
    return {"labels": labels, "dist": dist, "lat_ns": lat, "uses_index": f"{table}_ann" in plan}


# --------------------------------------------------------------------------- RLS (Part C)
def setup_rls(table: str = "tx_branch") -> None:
    """Roles, grants, policy, and the deliberately unsafe objects that the leak test probes."""
    conn = pg()
    for role, attr in (("analyst", "NOBYPASSRLS"), ("etl_job", "BYPASSRLS")):
        if not conn.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", (role,)).fetchone():
            conn.execute(f"CREATE ROLE {role} NOLOGIN {attr}")
    conn.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
    conn.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
    conn.execute(f"DROP POLICY IF EXISTS branch_isolation ON {table}")
    conn.execute(f"CREATE POLICY branch_isolation ON {table} FOR SELECT USING ({POLICY})")
    conn.execute(f"GRANT SELECT ON {table} TO analyst, etl_job")
    # unsafe on purpose: a view owned by a superuser and a SECURITY DEFINER function
    conn.execute(f"CREATE OR REPLACE VIEW {table}_owner_v AS SELECT id, branch_id, emb FROM {table}")
    conn.execute(f"CREATE OR REPLACE VIEW {table}_invoker_v WITH (security_invoker = true) AS "
                 f"SELECT id, branch_id, emb FROM {table}")
    for name, sec in (("definer", "SECURITY DEFINER"), ("invoker", "SECURITY INVOKER")):
        conn.execute(f"""CREATE OR REPLACE FUNCTION {table}_nn_{name}(q vector, k int)
            RETURNS TABLE (id bigint, branch_id int) LANGUAGE sql STABLE {sec} AS
            $$ SELECT id, branch_id FROM {table} ORDER BY emb <-> q LIMIT k $$""")
    conn.execute(f"GRANT SELECT ON {table}_owner_v, {table}_invoker_v TO analyst")
    conn.execute(f"GRANT EXECUTE ON FUNCTION {table}_nn_definer(vector, int), "
                 f"{table}_nn_invoker(vector, int) TO analyst")
    conn.close()


MODES = {
    # name: (SET statements, use the WHERE filter?, run as analyst under RLS?)
    "post-filter": (["SET hnsw.iterative_scan = off"], True, False),
    "iterative-strict": (["SET hnsw.iterative_scan = strict_order"], True, False),
    "iterative-relaxed": (["SET hnsw.iterative_scan = relaxed_order"], True, False),
    "exact-btree": (["SET hnsw.iterative_scan = off"], True, False),
    "rls": (["SET hnsw.iterative_scan = off"], False, True),
    "rls-iterative": (["SET hnsw.iterative_scan = strict_order"], False, True),
}


def _branch_sql(table: str, mode: str, use_where: bool) -> str:
    order = "(emb <-> %(q)s) + 0" if mode == "exact-btree" else "emb <-> %(q)s"   # +0 hides the ANN index
    where = "WHERE branch_id = %(b)s" if use_where else ""
    inner = f"SELECT id, branch_id, emb <-> %(q)s AS d FROM {table} {where} ORDER BY {order} LIMIT %(k)s"
    if mode == "iterative-relaxed":      # relaxed order can return rows slightly out of order: re-sort
        # PG 17+ may reuse the inner order and skip the sort; "+ 0" forces it (pgvector 0.8 README)
        return f"WITH c AS MATERIALIZED ({inner}) SELECT id, branch_id, d FROM c ORDER BY d + 0"
    return inner


def branch_search(table: str, mode: str, branch: int, Q: np.ndarray, k: int, ef: int) -> dict:
    """Filtered top-k for one branch. Returns rows, distances, latency, foreign rows, and the plan."""
    sets, use_where, as_analyst = MODES[mode]
    conn = pg()
    conn.execute(f"SET hnsw.ef_search = {int(ef)}")
    for s in sets:
        conn.execute(s)
    sql = _branch_sql(table, mode, use_where)
    found, foreign = [], 0
    lat = np.empty(len(Q), dtype=np.int64)

    def run(q):
        if not as_analyst:
            return conn.execute(sql, {"q": q, "b": branch, "k": k}, prepare=True, binary=True).fetchall()
        with conn.transaction():     # pooled-connection pattern: role and branch die with the transaction
            conn.execute("SET LOCAL ROLE analyst")
            conn.execute("SELECT set_config('app.branch_id', %s, true)", (str(branch),))
            return conn.execute(sql, {"q": q, "k": k}, prepare=True, binary=True).fetchall()

    for q in Q[:10]:
        run(q)
    for i, q in enumerate(Q):
        t0 = time.perf_counter_ns()
        rows = run(q)
        lat[i] = time.perf_counter_ns() - t0
        found.append([r[2] for r in rows])
        foreign += sum(1 for r in rows if r[1] != branch)
    with conn.transaction():
        if as_analyst:
            conn.execute("SET LOCAL ROLE analyst")
            conn.execute("SELECT set_config('app.branch_id', %s, true)", (str(branch),))
        plan = [r[0] for r in conn.execute("EXPLAIN " + sql.replace("%(k)s", str(k)),
                                           {"q": Q[0], "b": branch}).fetchall()]
    conn.close()
    return {"found_d": found, "lat_ns": lat, "foreign_rows": foreign, "plan": plan}


def plan_node(plan: list[str]) -> str:
    txt = " ".join(plan)
    for key, name in (("_ann", "HNSW index scan"), ("Bitmap", "btree bitmap + sort"),
                      ("Index Scan using tx_branch_branch", "btree index + sort"), ("Seq Scan", "seq scan + sort")):
        if key in txt:
            return name
    return plan[0].strip() if plan else "?"


def leak_probes(table: str, branch: int, other: int, q: np.ndarray, k: int = 10) -> list[dict]:
    """Each probe returns how many visible rows belong to a branch the caller is not entitled to."""
    conn = pg()
    count = f"SELECT count(*), count(*) FILTER (WHERE branch_id <> %s) FROM {table}"
    out = []

    def rec(name, rows_foreign, expect, note):
        out.append({"probe": name, "visible_rows": rows_foreign[0], "foreign_rows": rows_foreign[1],
                    "expected_foreign": expect, "pass": (rows_foreign[1] == 0) == (expect == 0), "note": note})

    with conn.transaction():
        conn.execute("SET LOCAL ROLE analyst")
        conn.execute("SELECT set_config('app.branch_id', %s, true)", (str(branch),))
        rec("analyst + SET LOCAL branch", conn.execute(count, (branch,)).fetchone(), 0, "đường an toàn")
    with conn.transaction():
        conn.execute("SET LOCAL ROLE analyst")
        rec("analyst, quên đặt branch", conn.execute(count, (branch,)).fetchone(), 0,
            "fail-closed: không có ngữ cảnh -> 0 dòng")
    # pooled connection: request 1 uses session-level SET, request 2 (another branch) forgets to set
    conn.execute("SET ROLE analyst")
    conn.execute("SELECT set_config('app.branch_id', %s, false)", (str(other),))
    conn.execute("RESET ROLE")
    with conn.transaction():
        conn.execute("SET LOCAL ROLE analyst")
        rec("pool: request trước SET (session), request sau quên", conn.execute(count, (branch,)).fetchone(), 1,
            "rò chéo chi nhánh: ngữ cảnh của request trước còn trên connection")
    conn.execute("RESET app.branch_id")
    with conn.transaction():
        conn.execute("SET LOCAL ROLE analyst")
        conn.execute("SELECT set_config('app.branch_id', %s, true)", (str(branch),))
        rec("view của superuser (security_invoker=false)",
            conn.execute(f"SELECT count(*), count(*) FILTER (WHERE branch_id <> %s) FROM {table}_owner_v",
                         (branch,)).fetchone(), 1, "view chạy bằng quyền owner -> bỏ qua RLS")
        rec("view security_invoker=true",
            conn.execute(f"SELECT count(*), count(*) FILTER (WHERE branch_id <> %s) FROM {table}_invoker_v",
                         (branch,)).fetchone(), 0, "sửa: view chạy bằng quyền người gọi")
        rec("hàm SECURITY DEFINER (top-k)",
            conn.execute(f"SELECT count(*), count(*) FILTER (WHERE branch_id <> %s) FROM {table}_nn_definer(%s, %s)",
                         (branch, q, k)).fetchone(), 1, "hàm chạy bằng quyền owner -> top-k toàn ngân hàng")
        rec("hàm SECURITY INVOKER (top-k)",
            conn.execute(f"SELECT count(*), count(*) FILTER (WHERE branch_id <> %s) FROM {table}_nn_invoker(%s, %s)",
                         (branch, q, k)).fetchone(), 0, "sửa: mặc định INVOKER")
    with conn.transaction():
        conn.execute("SET LOCAL ROLE etl_job")
        rec("role BYPASSRLS (etl_job)", conn.execute(count, (branch,)).fetchone(), 1,
            "đúng thiết kế cho ETL, nhưng phải nằm trong danh sách audit")
    conn.close()
    return out


# --------------------------------------------------------------------------- Qdrant (Part C contrast)
# Qdrant thresholds in KB. A filter matching fewer vectors than full_scan_threshold is answered by
# scanning the payload index (exact); larger filters walk the filter-aware HNSW graph.
QD_FULL_SCAN_KB = 100        # ~2 500 ten-dim vectors
QD_INDEXING_KB = 1000


def qdrant():
    from qdrant_client import QdrantClient

    return QdrantClient(host=QD_HOST, grpc_port=QD_GRPC, prefer_grpc=True, timeout=120, check_compatibility=False)


def qd_load(name: str, X: np.ndarray, branch: np.ndarray) -> float:
    from qdrant_client import models as m

    c = qdrant()
    if c.collection_exists(name):
        info = c.get_collection(name)
        if (c.count(name, exact=True).count == len(X) and (info.indexed_vectors_count or 0) >= len(X)
                and info.config.hnsw_config.full_scan_threshold == QD_FULL_SCAN_KB):
            return 0.0
    t0 = time.perf_counter()
    if c.collection_exists(name):
        c.delete_collection(name)
    # 180K x 10 dims is ~7 MB, below Qdrant's default 10 MB thresholds: without these two settings
    # no HNSW graph is built and every filtered query is a plain scan.
    c.create_collection(name, vectors_config=m.VectorParams(size=X.shape[1], distance=m.Distance.EUCLID),
                        hnsw_config=m.HnswConfigDiff(m=16, ef_construct=64, full_scan_threshold=QD_FULL_SCAN_KB),
                        optimizers_config=m.OptimizersConfigDiff(indexing_threshold=QD_INDEXING_KB))
    # payload index before upload: Qdrant then adds filter-aware links to the HNSW graph
    c.create_payload_index(name, "branch_id", field_schema=m.PayloadSchemaType.INTEGER)
    c.upload_collection(name, vectors=X, payload=[{"branch_id": int(b)} for b in branch],
                        ids=list(range(len(X))), batch_size=2048, parallel=1, wait=True)
    deadline = time.monotonic() + 900
    while True:                      # GREEN alone does not mean the HNSW graph covers every point
        info = c.get_collection(name)
        if info.status == m.CollectionStatus.GREEN and (info.indexed_vectors_count or 0) >= len(X):
            break
        if time.monotonic() > deadline:
            raise RuntimeError(f"Qdrant {name}: HNSW mới phủ {info.indexed_vectors_count}/{len(X)} điểm sau 15 phút")
        time.sleep(0.5)
    return round(time.perf_counter() - t0, 1)


def qd_branch_search(name: str, branch: int, Q: np.ndarray, k: int, ef: int) -> dict:
    from qdrant_client import models as m

    c = qdrant()
    flt = m.Filter(must=[m.FieldCondition(key="branch_id", match=m.MatchValue(value=int(branch)))])
    sp = m.SearchParams(hnsw_ef=int(ef))

    def run(q):
        return c.query_points(name, query=q.tolist(), limit=k, query_filter=flt, search_params=sp,
                              with_payload=["branch_id"]).points

    for q in Q[:10]:
        run(q)
    found, foreign = [], 0
    lat = np.empty(len(Q), dtype=np.int64)
    for i, q in enumerate(Q):
        t0 = time.perf_counter_ns()
        pts = run(q)
        lat[i] = time.perf_counter_ns() - t0
        found.append([p.score for p in pts])          # Euclid: score is the distance
        foreign += sum(1 for p in pts if p.payload["branch_id"] != branch)
    return {"found_d": found, "lat_ns": lat, "foreign_rows": foreign, "plan": [_qd_plan(c, name, branch)]}


def _qd_plan(c, name: str, branch: int) -> str:
    """Which path Qdrant's planner takes for this filter: payload-index scan or filtered HNSW."""
    from qdrant_client import models as m

    n = c.count(name, count_filter=m.Filter(must=[m.FieldCondition(key="branch_id", match=m.MatchValue(value=int(branch)))]),
                exact=True).count
    dim = c.get_collection(name).config.params.vectors.size
    limit = QD_FULL_SCAN_KB * 1024 // (dim * 4)
    path = "payload-index scan (exact)" if n < limit else "filtered HNSW"
    return f"qdrant {path}: {n} points match, full_scan_threshold ~{limit} vectors"
