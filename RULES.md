# Quy định làm bài

Bài làm cá nhân. Mỗi học viên dùng một mã duy nhất, đặt theo MSSV (ví dụ `hv2101234`), cho `--team` và cho `submission/race-config.json`. Được trao đổi cách hiểu khái niệm với bạn cùng lớp, nhưng số đo, bảng và câu trả lời phải là của chính bạn.

Chỉ sửa `submission/REPORT.md` và `submission/race-config.json`. Thư mục `results/` do `lab.py` sinh, không sửa tay. Giữ nguyên các tệp trong `FROZEN.sha256`: `lab.py`, `vlab/`, `compose.yaml`, `compose.small.yaml`, `requirements.txt`, `check_setup.py`, `download_data.py`, `labkit/` và `data/SHA256SUMS`. Không đưa `data/`, file zip dữ liệu, `.venv/`, cache hay `.env` vào commit.

## Dùng AI

Có thể dùng AI để giải thích khái niệm, đọc lỗi, gợi ý cách đo hoặc góp ý câu chữ. Bạn chịu trách nhiệm kiểm chứng mọi con số và lập luận trong báo cáo. Ở cuối `submission/REPORT.md`, ghi rõ AI được dùng vào việc gì (tra cứu, gỡ lỗi, soạn văn bản) hay không dùng, kèm tên công cụ và cách bạn đã kiểm tra lại.

Không đưa dữ liệu khách hàng thật, key hay token vào prompt. Lab chỉ dùng dữ liệu mô phỏng đã phát.

## Thiết bị và số đo

- Đo trên máy của bạn, với `compose.yaml` hoặc `compose.small.yaml` (máy dưới 8 lõi). Ghi rõ số lõi và file compose đã dùng vào báo cáo.
- Tắt các container khác trước khi đo.
- Thứ hạng Phần D lấy từ lượt giảng viên chạy lại, nên máy của bạn mạnh hay yếu không ảnh hưởng thứ hạng.

## Điều kiện áp trần

Một vi phạm dưới đây làm tổng điểm tối đa 40 sau khi tính điểm theo rubric.

- Sửa tệp frozen (`lab.py`, `vlab/`, hằng số `RACE`, `compose*.yaml`, ...) để vượt SLO hoặc đổi cách đo.
- Tạo số liệu, sửa `results/` bằng tay, hoặc dẫn số trong báo cáo không có trong `results/`.
- Chạy quá 3 lượt `race` với mã của mình, race dưới mã của người khác, hoặc nộp số đo chép từ máy của người khác.
- Đưa key, token hoặc thông tin xác thực vào commit.
