# Lỗi thường gặp

← [README](../README.md) · Chuẩn bị máy: [SETUP](SETUP.md) · Các phần lab: [LAB](LAB.md)

Các thông báo trích từ `check_setup.py` và `lab.py`. Không thấy lỗi của bạn ở đây thì chép nguyên thông báo hỏi giảng viên.

## Lỗi khi cài đặt và chạy lệnh

| Triệu chứng | Nguyên nhân | Cách gỡ |
|---|---|---|
| `python3: command not found` (Windows) | Windows dùng trình khởi chạy `py` | Thay `python3` bằng `py`, ví dụ `py check_setup.py` |
| Chữ tiếng Việt in ra lỗi font hoặc `UnicodeEncodeError` (Windows) | Console không dùng UTF-8 | Chạy `$env:PYTHONUTF8 = "1"` trong PowerShell trước khi gọi lệnh |
| `Cần Python 3.11, 3.12 hoặc 3.13` | Phiên bản Python ngoài dải đã thử | Cài Python 3.11–3.13, tạo lại `.venv` |
| `Thiếu gói: …` | Chưa kích hoạt venv hoặc chưa cài gói | Kích hoạt `.venv` rồi `pip install -r requirements.txt` |
| `Docker chưa chạy` | Docker Desktop hoặc daemon chưa bật | Mở Docker Desktop, hoặc `sudo systemctl start docker` |
| `Container … chưa chạy` hoặc `Cổng … chưa mở` | Chưa `up` hoặc container vừa khởi động | `docker compose up -d`, chờ vài giây rồi chạy lại `check_setup.py` |
| `Máy có N lõi; cần ít nhất 4` hoặc cảnh báo dưới 8 lõi | `compose.yaml` ghim lõi 0–7 | Máy 4–7 lõi: `docker compose -f compose.yaml -f compose.small.yaml up -d`, ghi số lõi vào báo cáo |
| `Có container khác đang chạy` | Container khác chiếm CPU, làm nhiễu số đo | `docker ps`, rồi `docker stop` các container không thuộc lab trước khi đo |
| `Thiếu dữ liệu …` | Chưa tải Cohere hoặc chưa giải nén zip PaySim | `python3 download_data.py`; giải nén `lab21-paysim.zip` ở thư mục gốc repo ([SETUP](SETUP.md), Bước 1) |
| `… sai checksum` | Tệp tải dở hoặc giải nén lỗi | Xoá tệp đó, chạy lại `python3 download_data.py` hoặc giải nén lại zip |
| `Thiếu … (giảng viên) hoặc … (sinh viên)` khi chạy `bank-prepare` | Chưa có `data/paysim/` | Giải nén `lab21-paysim.zip` ở thư mục gốc repo |
| `Index hiện tại của … là …; chạy: python lab.py build --engine …` | `build` thay index cũ cùng họ engine | Chạy đúng lệnh `build` mà thông báo gợi ý, rồi chạy lại lệnh |
| `Index … còn dữ liệu của một lượt churn/race bị dừng giữa chừng` | Ctrl+C hoặc lỗi giữa `churn`/`race`, hoặc chạy `--no-restore` | Build lại bằng lệnh in trong thông báo; recall đo trên index bẩn sẽ sai |
| `Chưa có lượt race nào.` khi chạy `leaderboard` | Chưa chạy `race` lần nào | Chạy `churn` để tập, rồi `race` khi đã chọn cấu hình |

## 10. Bẫy thường gặp (đã gặp khi soạn lab)

1. **Rò nhãn qua feature sau giao dịch** ([GUIDE mục 3.1](GUIDE.md#31-feature-bẫy-rò-nhãn-đã-gặp-khi-soạn-lab)). Kết quả catch = 1,0 là dấu hiệu cần nghi ngờ, không phải để ăn mừng.
2. **Superuser bỏ qua RLS** kể cả khi đã `FORCE`. Đo RLS bằng role thường.
3. **`relaxed_order` trả về thứ tự lệch.** Phải sắp xếp lại ở truy vấn ngoài, qua CTE `MATERIALIZED`.
4. **Payload index của Qdrant phải tạo trước khi nạp.** Tạo sau thì các segment cũ chưa có index lọc.
5. **VectorChord cần `SET vchordrq.probes`** trước `EXPLAIN`. **Index halfvec** chỉ được dùng khi truy vấn viết đúng biểu thức `emb::halfvec(768)`.
6. **Qdrant index bất đồng bộ.** Chờ `status=green` trước khi đo.
7. **Load generator chạy chung máy.** Xem `srvCPU` trước khi kết luận engine nào nhanh hơn.
8. **Container khác chiếm CPU.** Một số container (ví dụ CVAT) có restart policy `always` và tự bật lại sau khi Docker khởi động lại. Kiểm `docker ps` trước khi đua.
9. **Chỉ một index ANN cho mỗi họ engine trên bảng Cohere.** `build` thay index cũ, và `results/state.json` ghi index hiện tại. Muốn `sweep` hoặc `race` một engine khác cùng họ thì `build` lại trước.
