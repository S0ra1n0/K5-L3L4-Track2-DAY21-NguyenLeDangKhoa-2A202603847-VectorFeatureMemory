# Các mốc Day 21

Buổi học 150 phút: 20 phút mở đầu (đề bài của technical lead, đọc [GUIDE](docs/GUIDE.md) mục 2), sau đó các mốc dưới đây. CP0 làm ở nhà trước buổi.

| Mốc và thời lượng | Cần làm | Sản phẩm | Cần hiểu | Tự kiểm tra | Commit gợi ý |
|---|---|---|---|---|---|
| CP0, trước buổi (~45′ máy) | Chép dữ liệu, `docker compose up -d`, cài venv, `check_setup.py`, `prepare`, `bank-prepare` | `data/bank/tx-branch.parquet`, số kiểm độ trung thực | Ba tầng dữ liệu trả lời ba câu hỏi khác nhau; vì sao chỉ dùng feature trước giao dịch | `python3 check_setup.py` in `Sẵn sàng`; `prepare` in agreement@10 = 1.0 | `chore: chuẩn bị môi trường lab 21` |
| CP1, 20′ | Phần A: `fraud --index none`, build `pg-hnsw`, `ramp` | `results/fraud.csv`, `results/ramp.csv` | Ngân sách độ trễ, p99 so với trung bình, định luật Little, đầu gối | Cột `L=X*R` xấp xỉ `conc` trước đầu gối | `feat: phần A ngân sách SLO` |
| CP2, 30′ | Phần B: sweep `pg-hnsw` và build, sweep thêm ≥ 2 cấu hình, chạy lại 1 điểm 3 lần, `fraud` với HNSW và IVFFlat, `plot` | `results/sweep.csv`, `results/pareto.png`, các dòng B3 trong `fraud.csv` | Ba họ index và núm search; recall khác tỉ lệ bắt gian lận; fill < 1 không báo lỗi | Có ít nhất 1 cấu hình Postgres không phải HNSW float32 và 1 Qdrant có nén; có cấu hình `fill` < 1 | `feat: phần B đường cong recall-QPS` |
| CP3, 30′ | Phần C: `branch`, `leak` | `results/branch.csv`, `results/leak-*.json` | Lọc sau index; iterative scan; RLS fail-closed; 4 đường lách RLS | Tính fill kỳ vọng bằng tay và so với `branch.csv`; mọi chế độ có `foreign_rows` = 0 | `feat: phần C lọc theo chi nhánh và RLS` |
| CP4, 30′ | Phần D: `churn` để dượt, tối đa 3 lượt `race`, điền `race-config.json` | `results/leaderboard.csv`, `results/race-*.json`, `submission/race-config.json` | Đầu gối ở 16 client, độ tươi, xoá theo khách hàng, write ratio | `python lab.py leaderboard` có dòng `slo_met=True` của bạn; `python3 -m labkit` không báo lỗi race-config | `feat: phần D cấu hình đua` |
| CP5, 20′ + ở nhà | Phần E memo và hoàn thiện `REPORT.md` | `submission/REPORT.md` | Đánh đổi pgvector và Qdrant về vận hành, an toàn, pháp lý | Mọi số trong báo cáo có trong `results/`; `python3 -m labkit` in `Sẵn sàng nộp.` | `docs: báo cáo và memo lab 21` |

Một lượt `race` mất khoảng 70–90 s kể cả bước trả dữ liệu về tập gốc. `sweep` mặc định mất 1–3 phút mỗi cấu hình. Làm một mình thì tận dụng lúc máy chạy: trong khi `sweep`, `branch` hay `race` đang chạy, ghi số của lệnh trước vào `REPORT.md` và viết câu trả lời.
