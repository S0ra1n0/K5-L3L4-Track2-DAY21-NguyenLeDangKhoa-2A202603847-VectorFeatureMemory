# Nộp bài Day 21

1. Chạy đủ các lệnh của Phần A–D theo [LAB](docs/LAB.md), rồi `python lab.py plot` để sinh `results/pareto.png` và `results/ramp.png`.
2. Điền `submission/REPORT.md`. Mọi con số trong báo cáo phải có trong `results/`. Xoá hết các ô `_(điền)_`.
3. Điền `submission/race-config.json` bằng cấu hình đua bạn muốn giảng viên chạy lại:
   ```json
   {"team": "hv2101234", "engine": "qd-int8", "opt": "", "set": "ef=64"}
   ```
   `opt` giống hệt chuỗi `--opt` đã dùng khi `build` (chuỗi rỗng nếu dùng mặc định), `set` giống hệt `--set` của lượt race. Phải có một dòng trong `results/leaderboard.csv` khớp cả bốn trường.
4. Chạy `python3 -m labkit` (Windows: `py -m labkit`). Lệnh kiểm hình thức: tệp frozen còn nguyên, đủ tệp trong `results/`, báo cáo đã điền, `race-config.json` hợp lệ và khớp leaderboard, không quá 3 lượt race, không có key hay `.env` trong repo. Dòng `✗` là lỗi cần sửa, dòng `!` là cảnh báo. Kết quả `Sẵn sàng nộp.` không phải điểm.
5. Tạo repo **private** tên `K5-L3L4-Track2-DAY21-HoVaTen-MSSV-VectorFeatureMemory`, đẩy lên nhánh `main`, mời giảng viên với quyền đọc. Chạy `git rev-parse HEAD`. Nộp URL repo cùng SHA 40 ký tự của commit cuối trên LMS, kèm họ tên và MSSV.

| Phần | Đường dẫn |
|---|---|
| Phần A | `results/fraud.csv` (dòng `index=none`), `results/ramp.csv`, `results/ramp.png` |
| Phần B | `results/sweep.csv`, `results/pareto.png`, `results/fraud.csv`, `results/state.json` |
| Phần C | `results/branch.csv`, `results/leak-*.json` |
| Phần D | `results/leaderboard.csv`, `results/race-*.json`, `submission/race-config.json` |
| Phần viết | `submission/REPORT.md` (A–E, memo, ghi chú dùng AI) |

`data/` nằm trong `.gitignore`; không đẩy dữ liệu lên repo.

Hạn nộp là 48 giờ sau giờ kết thúc buổi học theo ICT (`Asia/Ho_Chi_Minh`, UTC+7). Ngày và giờ tuyệt đối lấy từ thông báo LMS của lớp. Trễ trừ 10 điểm với mỗi khoảng 24 giờ đã bắt đầu. Bài trễ được nhận tối đa 48 giờ. Giảng viên chạy lại Phần D sau hạn nộp, nên commit sau hạn không được xét.
