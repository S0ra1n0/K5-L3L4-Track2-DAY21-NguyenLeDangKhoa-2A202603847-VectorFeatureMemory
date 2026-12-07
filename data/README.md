# Dữ liệu Lab 21

Cohere 100K tự tải bằng `python3 download_data.py`. PaySim lấy từ file `lab21-paysim.zip` giảng viên phát qua LMS, giải nén ở thư mục gốc repo. Cách làm chi tiết ở [SETUP](../docs/SETUP.md), Bước 1. Xong thì chạy `python3 check_setup.py` để kiểm checksum (`SHA256SUMS`). Ngoài `SHA256SUMS` và tệp này, mọi thứ trong `data/` nằm trong `.gitignore`: không đẩy dữ liệu lên repo nộp bài.

| Đường dẫn | Nguồn | Giấy phép | Dùng ở |
|---|---|---|---|
| `paysim/paysim.csv` | Bản PaySim đầy đủ (6,36 triệu giao dịch, 494 MB), mirror Hugging Face `kohdified/synthetic-financial-data`. Có trong zip; `bank-prepare` dùng nó để sinh lại tập con bên dưới (seed 21), kết quả phải trùng checksum. | CC-BY-SA-4.0 | Kiểm cách lấy mẫu |
| `paysim/paysim-tx-100k.parquet`, `paysim/paysim-stats.json` | Tập con 100 000 hàng của PaySim: toàn bộ 8 213 ca gian lận cộng giao dịch hợp lệ lấy mẫu, kèm trọng số quy về tỉ lệ thật. Bản gốc: Lopez-Rojas, Elmir, Axelsson (2016), *PaySim: A financial mobile money simulator for fraud detection*. Bản dùng khi soạn lab lấy từ mirror Hugging Face `kohdified/synthetic-financial-data` (bản Kaggle: `ealaxi/paysim1`). | CC-BY-SA-4.0 | Phần A, B3; tham số cho bộ sinh tầng B |
| `raw/shuffle_train.parquet`, `raw/test.parquet`, `raw/neighbors.parquet` | Cohere 100K (768 chiều) của VectorDBBench, tải bằng `download_data.py` từ `https://assets.zilliz.com/benchmark/cohere_small_100k/`. Vector là đoạn văn Wikipedia, không phải giao dịch; lab chỉ dùng làm proxy độ khó. | Xem điều khoản của VectorDBBench và Cohere | Phần B, D |
| `bank/tx-branch.parquet` | Sinh trên máy bằng `python lab.py bank-prepare` (seed cố định), không phát kèm. | Sinh bởi lab | Phần C |

Tập con PaySim là dữ liệu phái sinh của một bộ CC-BY-SA-4.0, nên chia sẻ lại phải ghi công tác giả và giữ cùng giấy phép. PaySim là dữ liệu mô phỏng: không có khách hàng thật trong lab.
