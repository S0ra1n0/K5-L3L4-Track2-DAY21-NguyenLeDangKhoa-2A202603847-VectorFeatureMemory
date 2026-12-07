"""``python3 -m labkit [ĐƯỜNG_DẪN]``: kiểm hình thức bài Lab 21 trước khi đẩy lên repo nộp bài.

Chỉ soát hình thức: tệp frozen còn nguyên, đủ kết quả trong ``results/``, báo cáo không còn ô ``_(điền)_``,
``race-config.json`` hợp lệ và khớp một dòng leaderboard, không quá 3 lượt race, không lộ key.
Nội dung đúng hay sai và thứ hạng Phần D do giảng viên chấm. Chỉ dùng thư viện chuẩn, chạy được bằng Python 3.11+."""
from __future__ import annotations

import argparse
import ast
import csv
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

MAX_RACES = 3
REQ_FILES = ["sweep.csv", "ramp.csv", "pareto.png", "ramp.png", "state.json", "fraud.csv", "branch.csv",
             "leaderboard.csv", "race-attempts.csv"]
REPORT_SECTIONS = ["## Phần A", "## Phần B", "## Phần C", "## Phần D", "## Phần E", "## Ghi chú dùng AI"]
REQ_GLOBS = {"leak-*.json": "chạy `python lab.py leak`", "race-*.json": "chạy `python lab.py race ...`"}
PG_NOT_HNSW_F32 = {"pg-halfvec", "pg-vchordrq"}
QD_COMPRESSED = {"qd-int8", "qd-turbo", "qd-binary"}
SECRET_RE = re.compile(r"(sk-[A-Za-z0-9_-]{20,}|AKIA[0-9A-Z]{16}|gh[pousr]_[A-Za-z0-9]{30,}|hf_[A-Za-z0-9]{30,}"
                       r"|-----BEGIN [A-Z ]*PRIVATE KEY-----)")
SKIP_DIRS = {".git", ".venv", "venv", "data", "results", "__pycache__", ".cache", "node_modules"}


class KQ:
    def __init__(self):
        self.loi, self.canh_bao, self.dat = [], [], []

    def ok(self, s): self.dat.append(s)
    def err(self, s): self.loi.append(s)
    def warn(self, s): self.canh_bao.append(s)


def kv(s: str | None) -> dict:
    """Giống lab.kv: 'a=1,b=2' -> {'a': '1', 'b': '2'}."""
    s = (s or "").strip()
    try:
        return dict(p.split("=", 1) for p in s.split(",")) if s else {}
    except ValueError:
        return {"__invalid__": s}


def doc_csv(p: Path) -> list[dict]:
    with p.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def variants(g: Path) -> list[str]:
    """Đọc khoá của VARIANTS trong vlab/engines.py mà không import (tệp đó cần psycopg, qdrant-client)."""
    cay = ast.parse((g / "vlab/engines.py").read_text(encoding="utf-8"))
    for nut in cay.body:
        if isinstance(nut, ast.Assign) and any(getattr(t, "id", "") == "VARIANTS" for t in nut.targets):
            return [ast.literal_eval(k) for k in nut.value.keys]
    raise ValueError("vlab/engines.py không có VARIANTS")


def tep_la(g: Path, frozen: set[str]) -> list[str]:
    """Tệp .py có thể chen vào code frozen: tệp thêm trong gói frozen (vd. vlab/__init__.py), hoặc tệp ở
    thư mục gốc trùng tên một module mà code frozen import (Python tìm thư mục của script trước)."""
    goi = {Path(f).parent.as_posix() for f in frozen if f.endswith(".py") and "/" in f}
    la = [p.relative_to(g).as_posix() for d in sorted(goi) for p in sorted((g / d).glob("*.py"))
          if p.relative_to(g).as_posix() not in frozen]
    module = set()
    for f in frozen:
        if f.endswith(".py") and (g / f).is_file():
            try:
                cay = ast.parse((g / f).read_text(encoding="utf-8"))
            except (SyntaxError, UnicodeDecodeError):
                continue
            for nut in ast.walk(cay):
                if isinstance(nut, ast.Import):
                    module |= {a.name.split(".")[0] for a in nut.names}
                elif isinstance(nut, ast.ImportFrom) and nut.module and not nut.level:
                    module.add(nut.module.split(".")[0])
    module -= {Path(f).parts[0].removesuffix(".py") for f in frozen}
    la += sorted(p.name for p in g.iterdir() if p.is_file() and p.suffix == ".py" and p.stem in module)
    la += sorted(p.name for p in g.iterdir() if p.is_dir() and p.name in module and (p / "__init__.py").is_file())
    return la


def kiem_frozen(g: Path, k: KQ):
    mf = g / "FROZEN.sha256"
    if not mf.is_file():
        k.err("thiếu FROZEN.sha256")
        return
    dong = [d.split(None, 1) for d in mf.read_text(encoding="utf-8").splitlines() if d.strip()]
    sai = []
    for h, ten in dong:
        p = g / ten.strip()
        if not p.is_file():
            sai.append(f"{ten.strip()} bị xoá")
        elif hashlib.sha256(p.read_bytes()).hexdigest() != h:
            sai.append(f"{ten.strip()} bị sửa")
    for x in tep_la(g, {ten.strip() for _, ten in dong}):
        k.err(f"{x}: tệp lạ chen được vào code frozen khi chạy (không có trong FROZEN.sha256); xoá hoặc đổi tên tệp")
        sai.append(x)
    sua = [s for s in sai if s.endswith((" bị xoá", " bị sửa"))]
    for s in sua[:8]:
        k.err(f"{s} (tệp frozen; khôi phục bằng `git checkout -- <tệp>`)")
    if len(sua) > 8:
        k.err(f"... và {len(sua) - 8} tệp frozen khác")
    if not sai:
        k.ok(f"FROZEN.sha256: {len(dong)} tệp frozen còn nguyên")


def kiem_ket_qua(g: Path, k: KQ):
    r = g / "results"
    thieu = [f"results/{n}" for n in REQ_FILES if not (r / n).is_file()]
    for pat, goi_y in REQ_GLOBS.items():
        if not list(r.glob(pat)):
            thieu.append(f"results/{pat} ({goi_y})")
    if thieu:
        k.err("thiếu tệp kết quả: " + ", ".join(thieu))
    else:
        k.ok("results/: đủ các tệp kết quả bắt buộc")

    if (r / "sweep.csv").is_file():
        rows = doc_csv(r / "sweep.csv")
        cauhinh = {(x.get("engine", ""), x.get("build", "")) for x in rows}
        engines = {e for e, _ in cauhinh}
        if len(cauhinh) < 3:
            k.err(f"sweep.csv mới có {len(cauhinh)} cấu hình (engine, build); Phần B1 cần ít nhất 3")
        elif "pg-hnsw" not in engines:
            k.err("sweep.csv chưa có pg-hnsw (cấu hình gốc của Phần B1)")
        elif not engines & PG_NOT_HNSW_F32:
            k.err("sweep.csv chưa có cấu hình Postgres nào khác HNSW float32 (pg-halfvec hoặc pg-vchordrq)")
        elif not engines & QD_COMPRESSED:
            k.err("sweep.csv chưa có cấu hình Qdrant có nén (qd-int8, qd-turbo hoặc qd-binary)")
        else:
            k.ok(f"sweep.csv: {len(cauhinh)} cấu hình, đủ ràng buộc Phần B1")

    if (r / "fraud.csv").is_file():
        idx = {x.get("index") for x in doc_csv(r / "fraud.csv")}
        if "none" not in idx:
            k.err("fraud.csv chưa có dòng exact (`python lab.py fraud --index none`, Phần A2)")
        if not idx & {"hnsw", "ivfflat"}:
            k.err("fraud.csv chưa có dòng HNSW hoặc IVFFlat (Phần B3)")
        if "none" in idx and idx & {"hnsw", "ivfflat"}:
            k.ok("fraud.csv: có exact và ANN")

    if (r / "branch.csv").is_file():
        rows = doc_csv(r / "branch.csv")
        lo = [x for x in rows if str(x.get("foreign_rows", "0")) not in ("0", "")]
        if lo:
            k.warn(f"branch.csv có {len(lo)} dòng foreign_rows > 0: giải thích trong báo cáo mục C")
        k.ok(f"branch.csv: {len(rows)} dòng")


def kiem_race(g: Path, k: KQ, ds_engine: list[str]):
    p = g / "submission/race-config.json"
    if not p.is_file():
        k.err("thiếu submission/race-config.json")
        return
    try:
        cfg = json.loads(p.read_text(encoding="utf-8"))
    except ValueError as e:
        k.err(f"submission/race-config.json không phải JSON hợp lệ: {e}")
        return
    if not isinstance(cfg, dict):
        k.err("submission/race-config.json phải là một object JSON {\"team\": ..., \"engine\": ..., ...}")
        return
    thieu = [x for x in ("team", "engine", "opt", "set") if not isinstance(cfg.get(x), str)]
    if thieu:
        k.err("race-config.json thiếu khoá dạng chuỗi: " + ", ".join(thieu))
        return
    team, engine = cfg["team"].strip(), cfg["engine"].strip()
    if not team or not re.fullmatch(r"[A-Za-z0-9_-]+", team):
        k.err("race-config.json: `team` trống hoặc có ký tự lạ (chỉ chữ, số, -, _)")
        return
    if engine not in ds_engine:
        k.err(f"race-config.json: engine `{engine}` không có trong lab ({', '.join(ds_engine)})")
        return

    lb = g / "results/leaderboard.csv"
    if not lb.is_file():
        return
    rows = doc_csv(lb)
    cua_nhom = [x for x in rows if x.get("team") == team]
    if len(cua_nhom) > MAX_RACES:
        k.err(f"leaderboard có {len(cua_nhom)} lượt race của `{team}`; tối đa {MAX_RACES} (RULES)")
    else:
        k.ok(f"{len(cua_nhom)}/{MAX_RACES} lượt race của `{team}`")
    khac = sorted({x.get("team", "") for x in rows} - {team})
    if khac:
        k.warn("leaderboard có mã khác: " + ", ".join(khac) + "; mỗi học viên chỉ dùng một mã")
    so_json = len(list((g / "results").glob(f"race-{team}-*.json")))
    if so_json > MAX_RACES:
        k.err(f"có {so_json} tệp results/race-{team}-*.json; tối đa {MAX_RACES} lượt race")
    lt = g / "results/race-attempts.csv"
    if lt.is_file():
        so_luot = sum(1 for x in doc_csv(lt) if x.get("team") == team)
        if so_luot > MAX_RACES:
            k.err(f"results/race-attempts.csv ghi {so_luot} lượt race đã bắt đầu của `{team}` (tính cả lượt bị dừng); "
                  f"tối đa {MAX_RACES}")

    khop = [x for x in cua_nhom if x.get("engine") == engine and kv(x.get("build")) == kv(cfg["opt"])
            and kv(x.get("params")) == kv(cfg["set"])]
    if not khop:
        k.err(f"không có dòng leaderboard nào của `{team}` khớp engine={engine}, opt=`{cfg['opt']}`, "
              f"set=`{cfg['set']}`; `opt` phải trùng --opt lúc build (để trống nếu mặc định)")
    elif not any(x.get("slo_met") == "True" for x in khop):
        k.warn("cấu hình trong race-config.json chưa có lượt nào đạt SLO trên máy của bạn")
    else:
        best = max(float(x.get("qps") or 0) for x in khop if x.get("slo_met") == "True")
        k.ok(f"race-config.json khớp leaderboard, lượt đạt SLO tốt nhất {best:g} QPS "
             "(thứ hạng lấy từ lượt giảng viên chạy lại)")


def kiem_bao_cao(g: Path, k: KQ):
    p = g / "submission/REPORT.md"
    if not p.is_file():
        k.err("thiếu submission/REPORT.md")
        return
    s = p.read_text(encoding="utf-8")
    n = s.count("_(điền)_")
    mat = [h for h in REPORT_SECTIONS if h not in s]
    if n:
        k.err(f"submission/REPORT.md: còn {n} ô _(điền)_")
    if mat:
        k.err("submission/REPORT.md thiếu mục: " + ", ".join(h.lstrip("# ") for h in mat))
    if not n and not mat:
        k.ok("submission/REPORT.md: không còn ô _(điền)_, đủ các mục A–E và ghi chú dùng AI "
             "(nội dung do giảng viên chấm)")
    if re.search(r"(?i)13/2023", s) and not re.search(r"(?i)hết hiệu lực", s):
        k.warn("REPORT.md dẫn NĐ 13/2023: văn bản này hết hiệu lực từ 01/01/2026")


def tep_trong_repo(g: Path) -> list[Path]:
    try:
        r = subprocess.run(["git", "ls-files", "-co", "--exclude-standard", "-z"], cwd=g, capture_output=True,
                           timeout=30)     # -z: tên có dấu không bị git đặt trong ngoặc kép, escape
        if r.returncode == 0:
            return [g / x for x in r.stdout.decode("utf-8", "surrogateescape").split("\0") if x]
    except (FileNotFoundError, subprocess.TimeoutExpired):
        pass
    return [p for p in g.rglob("*") if p.is_file() and not (set(p.relative_to(g).parts[:-1]) & SKIP_DIRS)]


def kiem_bao_mat(g: Path, k: KQ):
    vi_pham = []
    for p in tep_trong_repo(g):
        rel = p.relative_to(g)
        if p.name == ".env" or p.name.startswith(".env."):
            vi_pham.append(f"{rel}: tệp .env không được nằm trong repo")
            continue
        if set(rel.parts) & {"data"} and rel.name not in ("SHA256SUMS", "README.md"):
            vi_pham.append(f"{rel}: dữ liệu không được đẩy lên repo")
            continue
        if not p.is_file() or p.stat().st_size > 2_000_000:
            continue
        try:
            if SECRET_RE.search(p.read_text(encoding="utf-8", errors="ignore")):
                vi_pham.append(f"{rel}: có chuỗi giống key hoặc private key")
        except OSError:
            pass
    for s in vi_pham[:8]:
        k.err(s)
    if not vi_pham:
        k.ok("không thấy .env, dữ liệu hay chuỗi giống key trong các tệp sẽ commit")


def kiem_git(g: Path, k: KQ):
    try:
        r = subprocess.run(["git", "status", "--porcelain", "--", "submission", "results"], cwd=g,
                           capture_output=True, text=True, timeout=30)
    except (FileNotFoundError, subprocess.TimeoutExpired):
        k.warn("không chạy được git; tự kiểm đã commit đủ trước khi nộp")
        return
    if r.returncode:
        k.warn("thư mục này không phải repo Git; bài nộp phải là repo private có commit")
    elif r.stdout.strip():
        k.warn(f"còn {len(r.stdout.strip().splitlines())} thay đổi chưa commit trong submission/ hoặc results/")
    else:
        k.ok("submission/ và results/ đã commit hết")


def main(argv=None):
    ap = argparse.ArgumentParser(prog="python3 -m labkit", description="Kiểm hình thức bài Lab Ngày 21.")
    ap.add_argument("path", nargs="?", default=".")
    a = ap.parse_args(argv)
    g = Path(a.path).resolve()
    if not (g / "lab.py").is_file() or not (g / "vlab/engines.py").is_file():
        print(f"  ✗ {g} không phải thư mục lab (không có lab.py, vlab/engines.py)")
        return 1
    k = KQ()
    kiem_frozen(g, k)
    kiem_ket_qua(g, k)
    kiem_race(g, k, variants(g))
    kiem_bao_cao(g, k)
    kiem_bao_mat(g, k)
    kiem_git(g, k)
    for s in k.dat:
        print("  ✓ " + s)
    for s in k.canh_bao:
        print("  ! " + s)
    for s in k.loi:
        print("  ✗ " + s)
    if k.loi:
        print(f"\nChưa đủ: {len(k.loi)} lỗi hình thức.")
        return 1
    print("\nSẵn sàng nộp.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
