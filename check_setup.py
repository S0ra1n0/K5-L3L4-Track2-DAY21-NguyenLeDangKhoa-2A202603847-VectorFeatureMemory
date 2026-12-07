#!/usr/bin/env python3
"""Kiểm máy trước buổi Ngày 21: Python, venv, gói, Docker, hai container, cổng, số lõi và checksum dữ liệu.

Chạy được bằng bất kỳ Python 3 nào; script tự tìm Python trong `.venv`. In "Sẵn sàng" là xong.
Script chỉ kiểm môi trường, không kiểm bài."""
import hashlib
import os
import socket
import subprocess
import sys
from pathlib import Path

G = Path(__file__).resolve().parent
GOI = ["psycopg", "pgvector", "qdrant_client", "numpy", "pandas", "pyarrow", "matplotlib", "faiss"]
CONG = {55433: "Postgres (d21lab-pg)", 56334: "Qdrant REST (d21lab-qdrant)", 56335: "Qdrant gRPC (d21lab-qdrant)"}
CONTAINER = ["d21lab-pg", "d21lab-qdrant"]
ok = True


def loi(s):
    global ok
    print("✗ " + s)
    ok = False


def chay(*args, timeout=60):
    env = {**os.environ, "PYTHONUTF8": "1"}
    return subprocess.run(list(map(str, args)), cwd=G, capture_output=True, text=True, timeout=timeout, env=env)


# 1. Python trong venv
venv = next((p for p in (G / ".venv/bin/python", G / ".venv/Scripts/python.exe") if p.is_file()), None)
if venv is None:
    print("! Chưa có .venv: `python3 -m venv .venv` rồi `pip install -r requirements.txt` (đang kiểm bằng Python hiện tại)")
    py = Path(sys.executable)
else:
    py = venv
    print("✓ Đã có .venv")
r = chay(py, "-c", "import sys; print('%d.%d.%d' % sys.version_info[:3])")
ban = r.stdout.strip()
if r.returncode or not ban:
    loi(f"Không chạy được {py}")
elif not ((3, 11) <= tuple(map(int, ban.split(".")[:2])) < (3, 14)):
    loi(f"Cần Python 3.11, 3.12 hoặc 3.13, đang có {ban}")
else:
    print(f"✓ Python {ban}")

# 2. Gói
r = chay(py, "-c", "import importlib.util,sys\nm=[g for g in sys.argv[1:] if importlib.util.find_spec(g) is None]\n"
         "print(','.join(m))", *GOI)
thieu = [x for x in r.stdout.strip().split(",") if x]
if r.returncode:
    loi("Không kiểm được gói Python: " + r.stderr.strip()[-200:])
elif thieu:
    loi("Thiếu gói: " + ", ".join(thieu) + "; chạy `pip install -r requirements.txt` trong venv")
else:
    print("✓ Đủ gói: " + ", ".join(GOI))

# 3. Tệp của lab
for f in ["lab.py", "vlab/engines.py", "vlab/bench.py", "vlab/data.py", "vlab/bank.py", "vlab/txstore.py",
          "compose.yaml", "compose.small.yaml", "requirements.txt", "download_data.py", "FROZEN.sha256", "data/SHA256SUMS",
          "submission/REPORT.md", "submission/race-config.json"]:
    if not (G / f).exists():
        loi(f"Thiếu {f}")

# 4. Số lõi
n = os.cpu_count() or 0
if n >= 8:
    print(f"✓ {n} lõi CPU: dùng `docker compose up -d`")
elif n >= 4:
    print(f"! {n} lõi CPU: dùng `docker compose -f compose.yaml -f compose.small.yaml up -d` và ghi vào báo cáo")
else:
    loi(f"Máy có {n} lõi; cần ít nhất 4")

# 5. Docker và container
try:
    r = chay("docker", "ps", "--format", "{{.Names}}")
    if r.returncode:
        loi("Docker chưa chạy: mở Docker Desktop hoặc `sudo systemctl start docker`")
    else:
        dang_chay = set(r.stdout.split())
        for c in CONTAINER:
            if c in dang_chay:
                print(f"✓ Container {c} đang chạy")
            else:
                loi(f"Container {c} chưa chạy: `docker compose up -d`")
        khac = sorted(dang_chay - set(CONTAINER))
        if khac:
            print("! Có container khác đang chạy, nên tắt trước khi đo: " + ", ".join(khac))
except (FileNotFoundError, subprocess.TimeoutExpired):
    loi("Không tìm thấy lệnh docker")

# 6. Cổng
for cong, ten in CONG.items():
    try:
        with socket.create_connection(("127.0.0.1", cong), timeout=2):
            print(f"✓ Cổng {cong} mở ({ten})")
    except OSError:
        loi(f"Cổng {cong} chưa mở ({ten})")

# 7. Checksum dữ liệu
sums = G / "data/SHA256SUMS"
if sums.is_file():
    for dong in sums.read_text(encoding="utf-8").splitlines():
        if not dong.strip():
            continue
        h, ten = dong.split(None, 1)
        p = G / ten.strip()
        if not p.is_file():
            loi(f"Thiếu dữ liệu {ten.strip()}: " + ("chạy `python3 download_data.py`" if "/raw/" in ten else "giải nén lab21-paysim.zip ở thư mục gốc repo") + " (README mục 4)")
            continue
        s = hashlib.sha256()
        with p.open("rb") as f:
            for khoi in iter(lambda: f.read(1 << 20), b""):
                s.update(khoi)
        if s.hexdigest() == h:
            print(f"✓ {ten.strip()} khớp checksum")
        else:
            loi(f"{ten.strip()} sai checksum: " + ("xoá tệp rồi chạy lại `python3 download_data.py`" if "/raw/" in ten else "giải nén lại lab21-paysim.zip") )

print("\nSẵn sàng" if ok else "\nChưa sẵn sàng: xem các dòng ✗ ở trên.")
sys.exit(0 if ok else 1)
