# Các phần lab: A–E

← [README](../README.md) · Kiến thức nền: [GUIDE](GUIDE.md) · Mốc và lệnh tự kiểm: [CHECKPOINTS](../CHECKPOINTS.md) · Rubric: [RUBRIC](../RUBRIC.md)

## 5. Phần A: ngân sách SLO (15 điểm, 20 phút)

```bash
python lab.py fraud --index none                          # PaySim: kNN chính xác, 1 client
python lab.py build --engine pg-hnsw && python lab.py ramp --engine pg-hnsw --set ef_search=40
```

- **A1.** Luồng phê duyệt có ngân sách 100 ms. Liệt kê các bước còn lại trong luồng (mạng, rule engine, model, ghi log, ...) và ước lượng thời gian cho từng bước. Từ đó lập luận vì sao bước tra vector nhận **p99 ≤ 25 ms**. Vì sao SLO đặt trên p99 chứ không phải trung bình?
- **A2.** Trên PaySim (bộ nhớ ~70 000 dòng × 10 chiều), kNN chính xác không dùng index có p50 và p99 bao nhiêu trên máy của bạn? Với quy mô này, có cần ANN không? Ở quy mô nào thì bắt buộc phải có? Ước lượng bằng cách nhân số dòng lên.
- **A3.** Từ `ramp` trên Cohere, tìm đầu gối, và kiểm cột `L=X*R` xấp xỉ `conc` (định luật Little). Nếu ngân hàng có 2 000 giao dịch thẻ/giây ở giờ cao điểm, cần bao nhiêu bản sao (replica) như máy của bạn để giữ p99 ≤ 25 ms?

## 6. Phần B: index và đánh đổi (20 điểm, 30 phút)

### B1–B2: đường cong recall–QPS trên Cohere (proxy độ khó)

Build và sweep **ít nhất 3 cấu hình**:
- `pg-hnsw` (đã build ở Phần A, chỉ cần sweep);
- ít nhất 1 cấu hình Postgres không phải HNSW float32;
- ít nhất 1 cấu hình Qdrant có nén.

```bash
python lab.py sweep --engine pg-hnsw                                   # index đã có từ Phần A
python lab.py build --engine pg-vchordrq && python lab.py sweep --engine pg-vchordrq
python lab.py build --engine qd-int8     && python lab.py sweep --engine qd-int8
python lab.py plot                       # results/pareto.png
```

Còn thời gian thì thêm `pg-halfvec`, `qd-binary` hoặc `faiss-ivfpq` (xem B1b). Không bắt buộc, nhưng có thêm điểm so sánh cho câu B1.

| Engine | Index | `--opt` | `--set` |
|---|---|---|---|
| `pg-hnsw` / `pg-halfvec` | HNSW float32 / float16 | `m=16,ef_construction=64` | `ef_search` |
| `pg-vchordrq` | IVF + RaBitQ | `lists=300,build_threads=4` | `probes`, `epsilon` |
| `qd-float` / `qd-int8` / `qd-turbo` / `qd-binary` | Qdrant HNSW, có hoặc không nén | `m=16,ef_construct=64`, cộng tuỳ chọn nén | `ef`, `rescore`, `oversampling` |
| `faiss-ivfpq` | IVF-PQ (FAISS, chạy trong tiến trình, chỉ đọc) | `nlist=300,m=96,nbits=8` | `nprobe`, `refine` |

- **B1.** Lập bảng cho từng cấu hình: build, dung lượng, RAM, recall và QPS tại điểm recall ≥ 0,90 rẻ nhất. VectorChord build nhanh hơn HNSW bao nhiêu lần, và đổi lại mất gì? Nếu có đo `halfvec`: dung lượng giảm bao nhiêu, và vì sao QPS có thể tăng?
- **B1b (tuỳ chọn, IVF-PQ).** PQ cắt vector 768 chiều thành `m` đoạn con, mỗi đoạn lưu bằng mã `nbits` bit (m=96, nbits=8: 3 072 B → 96 B mỗi vector).
  ```bash
  python lab.py build --engine faiss-ivfpq --opt nlist=300,m=96,nbits=8
  python lab.py sweep --engine faiss-ivfpq                        # refine=1: chỉ xếp hạng bằng mã PQ
  python lab.py sweep --engine faiss-ivfpq --set refine=4         # lấy 4k ứng viên PQ, chấm lại bằng vector gốc
  python lab.py build --engine faiss-ivfpq --opt nlist=300,m=48   # mã 48 B
  ```
  (i) Với `refine=1`, recall có chạm trần dù tăng `nprobe` không? Trần đó do IVF hay do PQ gây ra? (ii) `refine=4` đổi lại tốn gì: so `index_mb` với `refine_mb` trong `results/state.json`. Nếu phải giữ vector gốc để rerank thì PQ còn tiết kiệm RAM ở đâu? (iii) So với `pg-vchordrq` (IVF + RaBitQ) và `qd-int8`: cùng ý tưởng "tìm trên bản nén, chấm lại bằng bản gốc", khác ở cách nén nào? *Lưu ý:* `faiss-ivfpq` chạy ngay trong tiến trình client, không có mạng, SQL hay container, nên QPS là cận trên và không so ngang hàng với pg/qdrant. Engine này không ghi/xoá được, nên không dùng cho `churn`/`race`; không tính vào 3 cấu hình tối thiểu của B1.
- **B2.** Chạy lại một điểm 3 lần. QPS và recall dao động bao nhiêu giữa các lần? Khác biệt bao nhiêu giữa hai cấu hình thì mới đáng tin?

### B3: recall có phải chỉ số nghiệp vụ không? (PaySim)

Bộ nhớ gồm các giao dịch PaySim tới bước giờ ở phân vị 70. Truy vấn là các giao dịch *sau* thời điểm đó: toàn bộ ca gian lận và 5 000 ca hợp lệ. Chia theo thời gian để không rò dữ liệu tương lai.

Lab báo các cột:
- `fill`: tỉ lệ số dòng trả về trên k;
- `recall`: so với kNN chính xác, tính theo khoảng cách;
- `catch@1%`: tỉ lệ bắt được gian lận khi chỉ cho phép 1% giao dịch hợp lệ bị gắn cờ;
- `prec`: precision, quy về tỉ lệ gian lận thật nhờ trọng số;
- `AUC`;
- p50/p99 ở 1 client.

```bash
python lab.py fraud --index hnsw --opt m=16,ef_construction=64
python lab.py fraud --index hnsw --opt m=4,ef_construction=16 --values 5,10,20,40
python lab.py fraud --index ivfflat --opt lists=265
```

- **B3a.** Tìm cấu hình có `fill` < 1. Vì sao index trả về ít hơn k dòng? Lỗi này có phát sinh exception không? Bạn sẽ phát hiện nó trong production bằng metric nào?
- **B3b.** So sánh mức giảm recall với mức giảm catch@1% giữa (i) HNSW m=16 với `ef_search` nhỏ nhất và (ii) HNSW m=4. Hai cách làm recall giảm có làm catch giảm như nhau không? Giải thích. Mỗi lệnh `fraud --index hnsw` build lại đồ thị, và HNSW chọn tầng của nút ngẫu nhiên. Hãy chạy mỗi cấu hình ít nhất 2–3 lần trước khi kết luận, và so chênh lệch giữa hai cấu hình với chênh lệch giữa các lần build. Gợi ý: xem gian lận PaySim phân bố trong không gian feature thế nào, và hàng xóm nào quyết định điểm.
  - Kết luận cho hội đồng: nên đặt SLO trên recall, trên catch@FPR, hay trên cả hai? Vì sao?
- **B3c.** Dùng p99 của exact search ở Phần A2. Nếu exact đã nằm trong ngân sách, ANN mua được gì? Thử lập luận ở quy mô 100 triệu giao dịch.
- **B3d (thảo luận).** Tỉ lệ gian lận PaySim tăng mạnh từ tuần đầu sang các tuần sau. Hồ sơ gian lận trong bộ nhớ "già" đi thì điều gì xảy ra với catch? Liên hệ với luật độ tươi ở Phần D.

## 7. Phần C: lọc theo chi nhánh và RLS (20 điểm, 30 phút)

```bash
python lab.py branch     # 180K giao dịch, 300 truy vấn, k=10, ef_search=40; chi nhánh ~10%, ~1%, ~0,2%
python lab.py leak       # 8 phép thử rò rỉ
```

Các chế độ trong `branch`:

| Chế độ | SQL / cơ chế |
|---|---|
| `post-filter` | `WHERE branch_id = $b ORDER BY emb <-> q LIMIT k`, chạy bằng superuser |
| `iterative-strict` / `iterative-relaxed` | Thêm `SET hnsw.iterative_scan = …`. Bản relaxed sắp xếp lại qua CTE `MATERIALIZED` |
| `exact-btree` | `ORDER BY (emb <-> q) + 0` để giấu index ANN, nên planner phải dùng btree `branch_id` |
| `rls` / `rls-iterative` | `SET LOCAL ROLE analyst` cộng `set_config('app.branch_id', b, true)`, không có `WHERE` |
| `qdrant` | Filter `branch_id` trên payload index |

Lập bảng 3 chi nhánh × các chế độ, mỗi ô có fill / recall / p99, và cột `foreign_rows`. p99 ở đây là p99 của 300 truy vấn với 1 client, nên dao động giữa các lần chạy. Chạy lại trước khi kết luận về khác biệt dưới ~2×.

- **C1.** So `fill` của `post-filter` và `rls` ở cả ba chi nhánh. Tính fill kỳ vọng từ `ef_search` × tỉ lệ chi nhánh rồi so với số đo.
  - Một giao dịch viên ở chi nhánh 1% sẽ thấy gì trên màn hình?
  - Vì sao một kiểm thử chỉ đếm "không có dòng của chi nhánh khác" có thể báo đạt dù hệ thống đang hỏng?
- **C2.** Ở chi nhánh nhỏ nhất, xem cột `plan`: planner chọn đường nào? Vì sao đường đó cho recall như bạn đo được? Ở chi nhánh 10% thì exact-btree tốn bao nhiêu? Đề xuất luật chọn đường đi theo kích thước chi nhánh.
- **C3.** So `iterative-strict` với `iterative-relaxed`. Cái gì đổi lấy cái gì? Vì sao bản relaxed bắt buộc phải sắp xếp lại bên ngoài, và điều gì xảy ra nếu quên?
- **C4.** Đọc kết quả `leak`. Với mỗi phép thử, ghi: số dòng thấy được, số dòng của chi nhánh khác, và ý nghĩa. Với mỗi trong **bốn đường lách** ở [GUIDE mục 2.4](GUIDE.md#24-rls-cách-cô-lập-chi-nhánh-và-các-đường-lách), nêu cách sửa và viết **một kiểm thử tự động** (mô tả bằng lời hoặc SQL) để CI bắt được trước khi lên production.
- **C5.** Đọc cột `plan` của các dòng `qdrant`. Ở chi nhánh nào Qdrant tính exact, ở chi nhánh nào chỉ xấp xỉ, và vì sao? Ngưỡng `full_scan_threshold` (xem `vlab/txstore.py`) giống luật chọn đường bạn đề xuất ở C2 ra sao?
  - Qdrant không có RLS: ai đảm bảo filter `branch_id` luôn có mặt trong mọi request? Đề xuất một cơ chế (API gateway, collection riêng cho mỗi chi nhánh, JWT có claim, ...) và nêu cái giá của nó.

## 8. Phần D: cuộc đua "giờ cao điểm" (30 điểm, 30 phút)

Đua trên Cohere 100K (proxy độ khó). Hằng số nằm trong `lab.py` (`RACE`).

| Điều kiện | Giá trị | Lý do nghiệp vụ |
|---|---|---|
| Client đồng thời | 16 (closed loop), 60 s | Giờ cao điểm |
| Ghi song song | +50 hồ sơ mới/s | Ca gian lận vừa xác nhận |
| Xoá song song | 4 khách/s, xoá **mọi** dòng của khách (~2,9 dòng/khách) | Yêu cầu xoá dữ liệu cá nhân |
| recall@10 trên tập sống, đo sau lượt đua | ≥ 0,90 | Chất lượng hàng xóm |
| p99 toàn lượt | ≤ 25 ms | Ngân sách luồng phê duyệt (Phần A) |
| `insert_lag_p99_s` | ≤ 2 s | Cam kết độ tươi |
| Ghost hit (trả về dòng đã xoá trước khi truy vấn bắt đầu) | 0 | Xoá phải có hiệu lực |
| Lỗi | 0 | |
| Ghi kịp | ≥ 95% số insert và số khách cần xoá | DB phải nuốt kịp luồng ghi |
| **Điểm** | **QPS nếu đạt tất cả, ngược lại 0** | |

Rò rỉ chéo chi nhánh không được đo trong lượt đua. Phần đó đã chấm ở Phần C.

```bash
python lab.py build --engine <engine> --opt <tuỳ chọn build>
python lab.py churn --engine <engine> --set <núm>     # tập dượt, không tính lượt
python lab.py race --team hv2101234 --engine <engine> --set <núm>
python lab.py leaderboard
```

Luật:
- Tối đa **3 lượt race** mỗi học viên. `churn` là tập dượt, không giới hạn. Mỗi lần gọi `race` được ghi vào `results/race-attempts.csv` trước khi chạy, kể cả lượt lỗi giữa chừng; labkit đếm theo tệp này.
- Không sửa `compose.yaml`, `compose.small.yaml`, `vlab/` hay `RACE`. Chỉ được chọn engine, `--opt` và `--set`.
- Mỗi lượt tự trả dữ liệu về tập gốc. Nếu lượt lỗi hoặc bị Ctrl+C trước khi trả về xong, index bị đánh dấu "bẩn" trong `results/state.json` và lệnh sau sẽ yêu cầu `build` lại. `churn --no-restore` cố ý để index bẩn.
- Dùng một mã học viên duy nhất cho `--team`, đặt theo MSSV (ví dụ `hv2101234`), trùng với `team` trong `submission/race-config.json`.

**Thứ hạng tính trên máy giảng viên.** Mỗi học viên đua trên máy khác nhau, nên QPS giữa các máy không so trực tiếp được. Bạn điền cấu hình chọn vào `submission/race-config.json`:

```json
{"team": "hv2101234", "engine": "qd-int8", "opt": "m=16,ef_construct=64", "set": "ef=64"}
```

- `opt` phải giống hệt chuỗi `--opt` đã dùng khi `build` (để trống `""` nếu dùng mặc định); `set` giống hệt `--set` của lượt race tốt nhất.
- Sau hạn nộp, giảng viên build và race lại cấu hình này trên cùng một máy cho mọi học viên. Kết quả đạt SLO và thứ hạng QPS lấy từ lượt chạy lại đó. Chi tiết chấm ở [RUBRIC](../RUBRIC.md).
- QPS dao động giữa các lần chạy (câu B2). Đừng chọn cấu hình nằm sát ngưỡng SLO: một cấu hình đạt recall 0,901 trên máy của bạn có thể trượt trên máy khác.

Gợi ý, cần tự kiểm bằng số đo:
- Xem đầu gối của Phần A3. Ở 16 client, máy của bạn đang ở trước hay sau đầu gối? Núm search rẻ hơn ảnh hưởng thế nào tới p99 và hàng đợi?
- Một cấu hình có thể ghi đủ gần như mọi hàng mà vẫn trượt luật độ tươi. Luôn xem `insert_lag_p99_s` trong json, không chỉ `write_ratio`.

Bạn nộp kèm **5 câu giải thích**: vì sao chọn cấu hình này, dựa trên số đo nào ở Phần A–C.

## 9. Phần E: memo kiến trúc cho hội đồng rủi ro (15 điểm)

Tối đa 1 trang. Chọn một trong hai:
- **pgvector trong Postgres sẵn có**;
- **Qdrant tách riêng**, hoặc kết hợp.

Memo phải có:

1. **Số đo:** p99, QPS tại recall ≥ 0,90, catch@1% ở cấu hình chọn, fill ở chi nhánh 1%.
2. **Cô lập chi nhánh:** cơ chế nào, đã kiểm thử những đường rò nào (Phần C4), còn rủi ro nào.
3. **Dữ liệu nhạy cảm và quyền xoá:** dẫn đúng điều, khoản của Luật 91/2025/QH15 và Nghị định 356/2025 ([LEGAL_NOTES](LEGAL_NOTES.md)). Xoá được thực hiện thế nào: theo `customer_id` qua bảng lineage. Đo được `erasure_lag_p99_s` bao nhiêu, so với thời hạn 20 ngày thì nút thắt nằm ở kỹ thuật hay ở quy trình? VACUUM và optimizer ảnh hưởng gì tới việc dữ liệu biến mất khỏi đĩa, và điều đó có đáp ứng yêu cầu xoá "bằng biện pháp an toàn" không? Khi nào ngân hàng được giữ lại hồ sơ dù khách yêu cầu xoá, và lúc đó vector của khách nằm ở đâu?
4. **Vận hành theo TT 09/2020:** hệ thống thuộc cấp độ mấy (Điều 5); vector xếp vào loại thông tin nào và từ đó có phải mã hoá khi lưu không (Điều 4, 8); sao lưu và khôi phục (Điều 22); log (Điều 26); tài khoản dịch vụ và quản trị (Điều 28). Thêm một hệ thống thì phải làm thêm những gì?
5. **Rollback:** nếu index mới làm catch giảm sau khi triển khai, quay lại bằng cách nào và mất bao lâu?
6. **Giới hạn của bằng chứng:**
   - PaySim là dữ liệu mô phỏng;
   - Cohere chỉ là proxy độ khó;
   - closed loop đánh giá thấp đuôi độ trễ;
   - 100K vector nằm gọn trong RAM, khác quy mô thật.

## 11. Sản phẩm nộp

Chi tiết ở [SUBMISSION](../SUBMISSION.md). Tóm tắt:

1. `submission/REPORT.md` (3–5 trang): trả lời A1–A3, B1–B3, C1–C5, mỗi câu kèm số đo; bảng Phần B, bảng B3, bảng Phần C của bạn; dòng leaderboard và 5 câu giải thích; memo Phần E.
2. `submission/race-config.json`: cấu hình đua chọn để giảng viên chạy lại.
3. Thư mục `results/` (csv, json, `pareto.png`) do `lab.py` sinh, để người khác chạy lại được.
