# Rubric Day 21

Điểm D (đo lường) lấy từ tệp do `lab.py` sinh và từ lượt giảng viên chạy lại `submission/race-config.json`. Điểm J (lập luận) lấy từ `submission/REPORT.md`.

<!-- rubric:start -->
| ID | Hạng mục | Điểm | Loại | Bằng chứng |
|---|---|---:|---|---|
| R1 | Phần A. A1 ngân sách 100 ms chia theo bước và lý do đặt SLO trên p99 (5). A2 p50/p99 của exact search và ngưỡng quy mô cần ANN (4). A3 đầu gối, kiểm Little và số replica cho 2 000 TPS (6). | 15 | J | `results/fraud.csv`, `results/ramp.csv`, REPORT mục A |
| R2 | Phần B. B1 bảng ≥ 3 cấu hình (tính cả `pg-hnsw`), có ít nhất 1 Postgres không phải HNSW float32 và 1 Qdrant có nén, kèm `pareto.png` (8). B2 dao động qua 3 lần chạy và ngưỡng khác biệt đáng tin (3). B3a–B3d: fill < 1, recall khác catch, exact so với ANN, độ trôi (9). | 20 | D + J | `results/sweep.csv`, `results/pareto.png`, `results/fraud.csv`, REPORT mục B |
| R3 | Phần C. C1 fill kỳ vọng so với số đo và vì sao kiểm thử "0 dòng lạ" chưa đủ (6). C2 đường planner chọn và luật chọn đường, C3 strict so với relaxed (6). C4 kết quả 8 phép thử, cách sửa và kiểm thử CI cho 4 đường lách (5). C5 cơ chế bắt buộc filter cho Qdrant (3). | 20 | D + J | `results/branch.csv`, `results/leak-*.json`, REPORT mục C |
| R4 | Phần D. Đạt cả 6 điều kiện SLO trên lượt chạy lại của giảng viên (12). Thứ hạng QPS trong lớp, 0–10 tuyến tính theo hạng (10). 5 câu giải thích dẫn số đo Phần A–C (5). Báo cáo insert lag, erasure lag và write ratio của lượt tốt nhất (3). | 30 | D + J | `submission/race-config.json`, `results/leaderboard.csv`, `results/race-*.json`, REPORT mục D |
| R5 | Phần E, memo ≤ 1 trang. Số đo (3). Cô lập chi nhánh và rủi ro còn lại (4). Dữ liệu nhạy cảm, quyền xoá theo Luật 91/2025 và NĐ 356/2025, cơ chế xoá (4). Vận hành theo TT 09/2020, rollback và giới hạn bằng chứng (4). | 15 | J | REPORT mục E |
<!-- rubric:end -->

`final = min(100, R1 + R2 + R3 + R4 + R5)`, sàn 0. Các [điều kiện áp trần](RULES.md#điều-kiện-áp-trần) được xét sau khi tính điểm.

## Chấm Phần D

- Giảng viên build và race lại cấu hình trong `submission/race-config.json` của mọi học viên, trên cùng một máy, cùng một ngày.
- **SLO (12).** Đạt cả 6 điều kiện trên lượt chạy lại thì được 12.
  - Lượt chạy lại trượt nhưng dòng leaderboard của học viên khớp cấu hình đã đạt: chạy lại thêm một lần. Lần đó đạt thì được 12, vẫn trượt thì được 6.
  - Không có dòng leaderboard nào đạt khớp cấu hình: 0.
- **Thứ hạng (10).** Chỉ xếp các học viên đạt SLO trên lượt chạy lại, theo QPS. Với N học viên đạt, người hạng r được `10 × (N − r) / (N − 1)`, làm tròn 0,5; N = 1 thì được 10. Học viên không đạt SLO được 0.
- `race-config.json` không hợp lệ (thiếu khoá, engine không có trong lab, `opt`/`set` không khớp dòng leaderboard nào của học viên) thì SLO và thứ hạng đều 0.

## Điểm J

| Mức | Tỉ lệ điểm của câu | Điều kiện |
|---|---:|---|
| Tốt | 100% | Kết luận đúng, dẫn số đo của chính bạn kèm đường dẫn tệp, giải thích bằng cơ chế. |
| Đạt | ~70% | Kết luận đúng và có số đo, còn thiếu giải thích cơ chế. |
| Một phần | ~30% | Kết luận đúng nhưng chung chung, không có số. |
| Chưa đạt | 0 | Sai, bỏ trống, hoặc số không có trong `results/`. |

Ví dụ: câu A3 (6 điểm) ở mức Đạt được 4 điểm.

Memo Phần E dẫn NĐ 13/2023 như văn bản còn hiệu lực thì mục pháp lý được tối đa 1/4. Toàn báo cáo 3–5 trang, memo tối đa 1 trang.
