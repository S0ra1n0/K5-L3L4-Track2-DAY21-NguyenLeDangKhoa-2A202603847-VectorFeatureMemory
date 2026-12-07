"""Tải Cohere 100K (VectorDBBench) vào data/raw/ và kiểm SHA256 theo data/SHA256SUMS.

Chỉ dùng thư viện chuẩn, chạy được trên macOS, Linux và Windows:

    python3 download_data.py          # Windows: py download_data.py

Tệp đã có và đúng checksum thì bỏ qua. Tệp tải dở nằm ở `*.part`, chạy lại sẽ tải lại từ đầu.
PaySim không tải ở đây: giảng viên phát file zip (README mục 4, bước 1).
"""
from __future__ import annotations

import hashlib
import sys
import urllib.request
from pathlib import Path

G = Path(__file__).resolve().parent
NGUON = "https://assets.zilliz.com/benchmark/cohere_small_100k/"
TEP = {  # tên tệp: kích thước byte
    "shuffle_train.parquet": 312_790_919,
    "test.parquet": 3_126_879,
    "neighbors.parquet": 3_163_592,
}


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for khoi in iter(lambda: f.read(1 << 20), b""):
            h.update(khoi)
    return h.hexdigest()


def doc_sums() -> dict[str, str]:
    kq = {}
    for dong in (G / "data/SHA256SUMS").read_text(encoding="utf-8").splitlines():
        if dong.strip():
            h, ten = dong.split(None, 1)
            kq[ten.strip()] = h
    return kq


def tai(url: str, dich: Path, co: int) -> None:
    tam = dich.with_name(dich.name + ".part")
    req = urllib.request.Request(url, headers={"User-Agent": "lab21-download/1.0"})
    with urllib.request.urlopen(req, timeout=60) as r, tam.open("wb") as f:
        da = 0
        while True:
            khoi = r.read(1 << 20)
            if not khoi:
                break
            f.write(khoi)
            da += len(khoi)
            print(f"\r  {da / 1e6:7.1f} / {co / 1e6:.1f} MB", end="", flush=True)
    print()
    tam.replace(dich)


def main() -> int:
    sums = doc_sums()
    (G / "data/raw").mkdir(parents=True, exist_ok=True)
    loi = 0
    for ten, co in TEP.items():
        khoa = f"data/raw/{ten}"
        dich = G / khoa
        if dich.is_file() and sha256(dich) == sums[khoa]:
            print(f"✓ {khoa} đã có, khớp checksum")
            continue
        print(f"↓ {NGUON}{ten} ({co / 1e6:.1f} MB)")
        try:
            tai(NGUON + ten, dich, co)
        except OSError as e:
            print(f"✗ tải {ten} lỗi: {e}. Chạy lại lệnh, hoặc tải tay theo README mục 4.")
            loi += 1
            continue
        if sha256(dich) == sums[khoa]:
            print(f"✓ {khoa} khớp checksum")
        else:
            print(f"✗ {khoa} sai checksum: xoá tệp này rồi chạy lại")
            loi += 1
    pay = G / "data/paysim/paysim-tx-100k.parquet"
    if not pay.is_file():
        print("! Chưa có data/paysim/: giải nén lab21-paysim.zip (giảng viên phát qua LMS) ở thư mục gốc repo (README mục 4)")
    return 1 if loi else 0


if __name__ == "__main__":
    sys.exit(main())
