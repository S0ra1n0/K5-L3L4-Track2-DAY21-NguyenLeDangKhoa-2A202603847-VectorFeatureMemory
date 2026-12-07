# Chuẩn bị máy (CP0)

← [README](../README.md) · Lỗi thường gặp: [TROUBLESHOOTING](TROUBLESHOOTING.md)

Các script `check_setup.py`, `download_data.py` và `compose.yaml` nhắc "README mục 4": đó là trang này. README có bản rút gọn ở mục **Trước buổi học**.

## 4. Stack, ngân sách và chuẩn bị (làm trước buổi, CP0)

| Thành phần | Phiên bản | Ngân sách |
|---|---|---|
| PostgreSQL 18 + pgvector 0.8.2 + VectorChord 1.1.1 | `tensorchord/vchord-postgres:pg18-v1.1.1` | lõi 0–3 (cpuset), 3 GB RAM |
| Qdrant | `qdrant/qdrant:v1.20.3` (gRPC) | lõi 4–7 (cpuset), 3 GB RAM |
| Python 3.11–3.13 | psycopg 3, pgvector, qdrant-client, numpy, pandas, pyarrow, matplotlib (bản pin trong `requirements.txt`) | chạy trên host |

Cần Docker (Docker Desktop hoặc Docker Engine có Compose v2) và khoảng 6 GB RAM trống cho hai container.

**Bước 1: dữ liệu.** Có hai phần: tải về khoảng 510 MB, chiếm khoảng 820 MB trên đĩa sau khi giải nén. Tải ở nhà, trước buổi học.

*(a) Cohere 100K: tự tải* (~319 MB, nguồn công khai của VectorDBBench). Ở thư mục gốc repo, chạy:

```bash
python3 download_data.py        # Windows: py download_data.py
```

Script tải ba tệp vào `data/raw/` rồi kiểm SHA256. Tệp đã có và đúng checksum thì bỏ qua, nên chạy lại bao nhiêu lần cũng được. Script lỗi (mạng chặn, proxy) thì tải tay ba đường dẫn sau vào `data/raw/`, giữ nguyên tên tệp:

| Tệp | Dung lượng | Đường dẫn |
|---|---:|---|
| `shuffle_train.parquet` | 312,8 MB | https://assets.zilliz.com/benchmark/cohere_small_100k/shuffle_train.parquet |
| `test.parquet` | 3,1 MB | https://assets.zilliz.com/benchmark/cohere_small_100k/test.parquet |
| `neighbors.parquet` | 3,2 MB | https://assets.zilliz.com/benchmark/cohere_small_100k/neighbors.parquet |

```bash
mkdir -p data/raw && cd data/raw
curl -fLO https://assets.zilliz.com/benchmark/cohere_small_100k/shuffle_train.parquet
curl -fLO https://assets.zilliz.com/benchmark/cohere_small_100k/test.parquet
curl -fLO https://assets.zilliz.com/benchmark/cohere_small_100k/neighbors.parquet
cd ../..
```

Trên Windows PowerShell, thay `curl -fLO <url>` bằng `Invoke-WebRequest <url> -OutFile <tên tệp>`. Tải tay xong, `python3 check_setup.py` sẽ kiểm checksum.

*(b) PaySim: giảng viên phát file zip* `lab21-paysim.zip` (~180 MB, giải nén ra ~500 MB) qua LMS. Zip có sẵn thư mục `data/paysim/`, gồm:
- `paysim.csv`: bản PaySim đầy đủ (6,36 triệu giao dịch, bản mirror trên Hugging Face `kohdified/synthetic-financial-data`);
- `paysim-tx-100k.parquet` và `paysim-stats.json`: tập con 100 000 hàng và số thống kê tham chiếu, sinh từ `paysim.csv`;
- `SHA256SUMS`: checksum của ba tệp trên;
- `NGUON.txt`: ghi công tác giả PaySim và giấy phép CC-BY-SA-4.0. Nếu chia sẻ lại dữ liệu, giữ tệp này đi kèm.

Giải nén ở thư mục gốc repo để các tệp nằm đúng `data/paysim/`:

```bash
unzip lab21-paysim.zip          # Windows: Expand-Archive lab21-paysim.zip -DestinationPath .
```

Có `paysim.csv` thì `bank-prepare` (bước 3) sinh lại tập con từ bản đầy đủ với seed cố định, nên bạn tự kiểm được cách lấy mẫu. Tập con sinh lại phải trùng checksum với bản trong zip.

Thư mục `data/` đã nằm trong `.gitignore` (trừ `SHA256SUMS` và `README.md`), nên dữ liệu không bị đẩy lên repo nộp bài.

**Bước 2: môi trường.**

```bash
docker compose up -d                       # d21lab-pg :55433, d21lab-qdrant :56334/:56335
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
python3 check_setup.py                     # kiểm Python, gói, Docker, cổng, checksum dữ liệu
```

Trên Windows, chạy trong PowerShell: `py -m venv .venv`, `.venv\Scripts\Activate.ps1`, đặt `$env:PYTHONUTF8 = "1"` để in được tiếng Việt, rồi `py check_setup.py`.

**Máy dưới 8 lõi.** `compose.yaml` ghim lõi 0–7. Máy có 4–7 lõi thì bật thêm file ghi đè, ghim mỗi engine 2 lõi:

```bash
docker compose -f compose.yaml -f compose.small.yaml up -d
```

Số đo khi đó không so được với máy của người khác. Điều này không ảnh hưởng thứ hạng Phần D, vì giảng viên chạy lại cấu hình của mọi học viên trên cùng một máy ([LAB](LAB.md), mục 8). Ghi rõ số lõi vào báo cáo.

**Bước 3: chuẩn bị dữ liệu.**

```bash
python lab.py prepare          # Cohere: agreement@10 phải bằng 1.0
python lab.py bank-prepare     # sinh data/bank/tx-branch.parquet và in số kiểm định độ trung thực
```

Khi `check_setup.py` in `Sẵn sàng` và hai lệnh trên chạy xong, máy đã sẵn sàng cho buổi lab.

Trước khi đo, tắt mọi container khác (CVAT, notebook, ...). Trên máy soạn lab, chỉ tắt một CVAT đang rảnh đã làm QPS của Qdrant tăng ~28%.
