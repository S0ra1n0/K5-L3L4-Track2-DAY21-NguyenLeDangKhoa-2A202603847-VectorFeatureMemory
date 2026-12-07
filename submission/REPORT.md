# Báo cáo Lab 21: tra giao dịch tương tự trong luồng phê duyệt thẻ

Họ tên: Nguyễn Lê Đăng Khoa · MSSV: 2A202603847 · Mã học viên (`--team`): hv03847

Máy đo: CPU Intel Core i7-11800H, 8 lõi vật lý / 16 luồng, RAM 31,7 GB, hệ điều hành Windows 11, compose dùng (`compose.yaml` hay thêm `compose.small.yaml`): `compose.yaml`

Quy ước: mọi con số phải có trong `results/`. Ghi đường dẫn tệp và dòng (hoặc tham số) sau mỗi số. 3–5 trang, memo Phần E tối đa 1 trang.

## Phần A: ngân sách SLO

**A1.** Bảng chia ngân sách 100 ms:

| Bước trong luồng phê duyệt | Ước lượng (ms) | Lý do |
|---|---:|---|
| Mạng (Terminal -> Cổng thanh toán -> Ngân hàng) | ≤ 15 | Qua nhiều chặng mạng |
| Nhận request, Validate & Verify | ≤ 10 | Kiểm dữ liệu và tra trạng thái thẻ |
| Tra feature | ≤ 10 | Đọc key-value hoặc cache |
| Tra vector | ≤ 25 (p99) | Tra từ đề bài _(`docs/GUIDE.md` mục 2.1)_ |
| Model chấm điểm và rule engine | ≤ 15 | Chạy model và kiểm các luật cứng |
| Ghi log & audit | ≤ 5 | Trace để kiểm toán |
| Trả kết quả | ≤ 5 | Mạng chiều về |
| Biên dự phòng | ≤ 15 | Connection & Retry |
| __Tổng__ | __≤ 100__ | __So với ngân sách 100ms__ |

Vì sao SLO đặt trên p99 chứ không phải trung bình: Vì trung bình cộng các request lại rồi chia đều, nên sẽ có 1 vài request rất chậm bị che mất, bằng chứng:

| Dòng | mean | p99 |
|---|---|---|
| Lượt 1, conc = 1 |	7,61 ms	| 93,27 ms |
| Lượt 2, conc = 16	| 5,52 ms	| 10,45 ms |
| Lượt 2, conc = 64	| 23,85 ms |	46,14 ms |
_(nguồn: `results/ramp.csv`, lượt 16:38 và 16:39)_

Dòng đầu: trung bình 7,61 ms trông như "đạt 25 ms rất thoải mái", nhưng p99 là 93 ms, tức gần nguyên ngân sách 100 ms của cả luồng. 

Dù là 1% nhưng với 2 000 transaction/giây thì sẽ là 20 transaction mỗi giây, tương đương với 20 x 3 600 = 72 000 transaction mỗi giờ. Mỗi giao dịch chậm ở đuôi là một giao dịch vượt ngân sách, rơi sang giám sát bất đồng bộ, và gian lận có thể lọt qua. Luồng có nhiều bước nối tiếp, nên đuôi của từng bước dồn vào đuôi của cả luồng.

**A2.** p50 và p99 của exact search trên PaySim (`results/fraud.csv`, dòng `index=none`):

| Thông số	| Giá trị |
|---|---|
| p50	| 13,195 ms (làm tròn 13,20) |
| p99	| 19,585 ms (làm tròn 19,59) |
| Bộ nhớ	| 70 119 dòng × 10 chiều |
| Số truy vấn	| 9 526, chạy 1 client |

_(nguồn: `results/fraud.csv`)_

Có cần ANN ở quy mô này không, và từ quy mô nào thì bắt buộc:

- __Còn dư bao nhiêu so với ngân sách:__ 25 − 19,59 = 5,41 ms, và 25 / 19,59 ≈ 1,28 lần.

- __Số dòng tối đa trước khi p99 vượt 25 ms:__ N_max ≈ 70 119 × (25 / 19,585) ≈ 89505, so với 70 119, thấy được biên khá mỏng, vượt ngưỡng đó thì exact dự kiến trượt SLO. Dữ liệu ngân hàng tăng mỗi ngày nên vượt ngưỡng là chuyện sớm muộn. Nhưng xét về thông lượng và chi phí, ngay ở 70K đã phải dùng ANN.

- __Ở quy mô 100 triệu giao dịch:__ p99 ≈ 19,585 × (100 000 000 / 70 119) ≈ 27931 ms ≈ 27,93 s, hơn gấp 1 000 lần con số 25 ms.

- Mỗi truy vấn exact chiếm một lõi khoảng 13,2 ms (p50). Một lõi phục vụ được khoảng 1 000 / 13,2 ≈ 75,76 truy vấn/giây. Postgres được ghim 4 lõi, nên tối đa khoảng 4 × con số đó, tức ≈ 300 truy vấn/giây. 2 000 / 303 ≈ 6,6, tức cần khoảng 7 máy nếu dùng exact, so với 1 máy ANN `pg-hnsw` đạt 2 700–3 000 QPS (`results/ramp.csv`). Số ANN này đo trên Cohere 768 chiều, khó hơn nhiều so với PaySim 10 chiều. ANN vẫn nhanh hơn exact dù chạy bài khó hơn, nên kết luận càng chắc.

- Exact quét mọi dòng nên chi phí tăng tuyến tính theo N. ANN chỉ duyệt một phần nhỏ (với HNSW là số bước trên đồ thị, điều khiển bằng `ef_search`) nên tăng rất chậm theo N. Cái giá phải trả là recall < 1.

__-> Bắt buộc ANN ngay ở 70K vì thông lượng (khoảng 7 máy exact so với 1 máy ANN); riêng độ trễ thì exact trượt SLO từ khoảng 89 500 dòng__

___Giới hạn:___

- p99 đo ở 1 client, nên dưới tải thật sẽ chậm hơn.
- Phép nhân tuyến tính chỉ là ước lượng: thực tế cache và RAM làm đường cong không thẳng hẳn.

**A3.** Số đo `ramp` (nguồn: `results/ramp.csv`, `results/ramp.png`; engine `pg-hnsw`, `ef_search=40`, closed loop 10 s mỗi mức; lượt 1 = 7 dòng đầu, 16:38:18–16:39:38; lượt 2 = 7 dòng sau, 16:39:58–16:41:18):

| conc | QPS L1 | QPS L2 | mean ms L1 | mean ms L2 | p99 ms L1 | p99 ms L2 | L=X*R L1 | L=X*R L2 | srvCPU L1 | srvCPU L2 |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | 131,4 | 561,4 | 7,61 | 1,78 | 93,27 | 3,23 | 1,00 | 1,00 | 0,44 | 0,79 |
| 2 | 1 128,5 | 1 163,8 | 1,77 | 1,72 | 3,75 | 3,02 | 2,00 | 2,00 | 1,53 | 1,51 |
| 4 | 2 117,0 | 2 238,3 | 1,89 | 1,79 | 3,67 | 3,13 | 4,00 | 4,01 | 2,95 | 2,98 |
| 8 | 2 990,0 | 3 013,7 | 2,68 | 2,65 | 5,33 | 4,77 | 8,01 | 7,99 | 4,32 | 4,32 |
| 16 | 2 703,9 | 2 900,3 | 5,92 | 5,52 | 13,18 | 10,45 | 16,01 | 16,01 | 4,30 | 4,36 |
| 32 | 2 453,0 | 2 762,7 | 13,06 | 11,59 | 36,27 | 20,91 | 32,04 | 32,02 | 4,39 | 4,34 |
| 64 | 2 454,6 | 2 687,0 | 26,17 | 23,85 | 62,92 | 46,14 | 64,24 | 64,08 | 4,15 | 4,22 |

Ghi chú: dòng conc = 1 của lượt 1 chạy ngay sau khi khởi động lại Docker (cache còn nguội); quyết định __giữ__, làm ví dụ cho đuôi khi hệ thống vừa khởi động.

**Đầu gối.**

- Đầu gối ở conc = 8. QPS đỉnh: 3 013,7 (lượt 2); sau mức này QPS giảm liên tục (trừ lượt 1, conc 64 tăng 1 chút so với conc 32).
- CPU server: srvCPU chạm khoảng 4,2-4,4 lõi từ conc = 8; Postgres được ghim 4 lõi (0–3, `compose.yaml`, `docs/SETUP.md`).
- Cơ chế: Postgres chỉ có 4 lõi, khi srvCPU chạm khoảng 4 thì CPU đang hoạt động hết công suất. Request mới của client phải đợi, thời gian chờ đó cộng thẳng vào latency, vì vậy mean và p99 tăng trong khi QPS không tăng.
- p99 sau đầu gối (lượt 2): conc 8 → 16 → 32 → 64 = 4,77 → 10,45 → 20,91 → 46,14 ms.

**Kiểm Little (`L=X*R` so với `conc`).**

| conc | `L=X*R` L1 | lệch L1 | lệch L1 (%) | `L=X*R` L2 | lệch L2 | lệch L2 (%) |
|---:|---:|---:|---:|---:|---:|---:|
| 1 | 1,00 | 0,00 | 0,0 | 1,00 | 0,00 | 0,0 |
| 2 | 2,00 | 0,00 | 0,0 | 2,00 | 0,00 | 0,0 |
| 4 | 4,00 | 0,00 | 0,0 | 4,01 | +0,01 | 0,3 |
| 8 | 8,01 | +0,01 | 0,1 | 7,99 | −0,01 | 0,1 |
| 16 | 16,01 | +0,01 | 0,1 | 16,01 | +0,01 | 0,1 |
| 32 | 32,04 | +0,04 | 0,1 | 32,02 | +0,02 | 0,1 |
| 64 | 64,24 | +0,24 | 0,4 | 64,08 | +0,08 | 0,1 |

_(nguồn: cột `littles_L` trong `results/ramp.csv`; lệch = `L=X*R` − `conc`, lệch % = lệch / `conc`)_

- Nhận xét: lệch lớn nhất 0,24 (0,4%) ở lượt 1, conc = 64; mọi dòng còn lại ≤ 0,08.
- Bằng chứng: trước đầu gối conc = 4 → `L=X*R` = 4,00 ở lượt 1 và = 4,01 ở lượt 2; sau đầu gối conc = 16 → `L=X*R` = 16,01 ở cả 2 lượt.
- Ý nghĩa: `L=X*R` ≈ `conc` nên phép đo có nhất quán, và không có request bị đếm sai hay thiếu.
- Theo lượt 2, mean đi 2,65 → 5,52 → 11,59 → 23,85 ms (conc 8 → 16 → 32 → 64), tức là gần gấp đôi mỗi lần conc gấp đôi, trong khi QPS gần như đứng yên khoảng 2 700–3 000. Cột mean sau đầu gối: QPS không tăng nữa nhưng mean tăng. Request đang phải nằm trong hàng đợi trong lúc chưa được CPU xử lý.

**Số replica cho 2 000 TPS.**

- a. QPS an toàn của 1 máy: chọn conc = 4 vì nằm __trước đầu gối__, QPS cao, có thể không bằng các conc lớn hơn nhưng bù lại p99 lại thấp hơn rất nhiều; lấy QPS lượt kém hơn = 2 117,0. Loại conc = 32 vì vượt ngưỡng 25 ms (p99 L1 = 36,27 > 25).
- b. Số replica = ⌈2 000 / 2 117⌉ = 1 (chính xác là khoảng 0,945, ở đây làm tròn số nguyên).
- c. Dự phòng: Có 1 máy mà hỏng thì sẽ còn 0 máy. Nếu 1 máy hỏng thì máy còn lại gánh được (2 117 > 2000). Có thể chọn 2 nhưng mà tính thêm việc biên khá mỏng (chỉ hơn 6%), nên chốt 3 máy.
- d. Giới hạn: số đo trên Cohere 768 chiều (proxy độ khó, không phải giao dịch thật); client sinh tải chạy chung máy với server; closed loop đánh giá đuôi thấp hơn thực tế (`docs/GUIDE.md` mục 2.6). QPS dao động khoảng 6% giữa hai lượt, `ef_search=40` chưa biết có đạt recall 0,90 hay không.

## Phần B: index và đánh đổi

**B1.** Bảng cấu hình (ít nhất 3, tính cả `pg-hnsw`, có ít nhất 1 Postgres không phải HNSW float32 và 1 Qdrant có nén). Kèm `results/pareto.png`.

| engine | `--opt` | build (s) | dung lượng (MB) | RAM (MB) | `--set` rẻ nhất đạt recall ≥ 0,90 | recall | QPS |
|---|---|---:|---:|---:|---|---:|---:|
| _(điền)_ | _(điền)_ | _(điền)_ | _(điền)_ | _(điền)_ | _(điền)_ | _(điền)_ | _(điền)_ |

VectorChord so với HNSW (thời gian build và cái giá phải trả): _(điền)_. `halfvec` giảm dung lượng bao nhiêu, và vì sao QPS có thể tăng: _(điền)_

**B2.** Ba lần chạy lại cùng một điểm (cấu hình: _(điền)_): QPS _(điền)_, recall _(điền)_. Khác biệt tối thiểu đáng tin giữa hai cấu hình: _(điền)_

**B3.** Bảng PaySim (`results/fraud.csv`):

| index | tham số | recall@k | fill | catch@1% | AUC | p99 (ms) |
|---|---|---:|---:|---:|---:|---:|
| _(điền)_ | _(điền)_ | _(điền)_ | _(điền)_ | _(điền)_ | _(điền)_ | _(điền)_ |

- **B3a.** Cấu hình có `fill` < 1, vì sao, có exception không, metric production nào phát hiện: _(điền)_
- **B3b.** Mức giảm recall so với mức giảm catch@1% ở (i) `ef_search` nhỏ nhất và (ii) m=4, và cơ chế: _(điền)_
- **B3c.** Exact so với ANN, và lập luận ở quy mô 100 triệu giao dịch: _(điền)_
- **B3d.** Độ trôi theo tuần và liên hệ với luật độ tươi: _(điền)_

## Phần C: lọc theo chi nhánh và RLS

Bảng Phần C (`results/branch.csv`):

| chi nhánh (tỉ lệ) | chế độ | fill | recall | p99 (ms) | `foreign_rows` | `plan` |
|---|---|---:|---:|---:|---:|---|
| _(điền)_ | _(điền)_ | _(điền)_ | _(điền)_ | _(điền)_ | _(điền)_ | _(điền)_ |

- **C1.** Fill kỳ vọng tính tay (`ef_search` × tỉ lệ chi nhánh) so với số đo, và vì sao kiểm thử "0 dòng lạ" chưa đủ: _(điền)_
- **C2.** Đường planner chọn ở chi nhánh nhỏ nhất, chi phí exact-btree ở chi nhánh 10%, luật chọn đường theo kích thước chi nhánh: _(điền)_
- **C3.** `iterative-strict` so với `iterative-relaxed`, và vì sao phải sắp xếp lại bên ngoài: _(điền)_
- **C4.** Kết quả `leak` (`results/leak-*.json`):

| phép thử | số dòng thấy | dòng chi nhánh khác | ý nghĩa |
|---|---:|---:|---|
| _(điền)_ | _(điền)_ | _(điền)_ | _(điền)_ |

  Cách sửa và kiểm thử CI cho từng đường lách trong bốn đường ở docs/GUIDE.md mục 2.4: _(điền)_
- **C5.** Cơ chế bắt buộc filter `branch_id` cho Qdrant và cái giá của nó: _(điền)_

## Phần D: cuộc đua giờ cao điểm

Dòng leaderboard tốt nhất (`results/leaderboard.csv`) và `results/race-*.json` tương ứng: _(điền)_

`insert_lag_p99_s`: _(điền)_ · `erasure_lag_p99_s`: _(điền)_ · `write_ratio`: _(điền)_

Năm câu giải thích, mỗi câu dẫn số đo Phần A–C:
1. _(điền)_
2. _(điền)_
3. _(điền)_
4. _(điền)_
5. _(điền)_

## Phần E: memo kiến trúc cho hội đồng rủi ro (tối đa 1 trang)

Lựa chọn (pgvector trong Postgres sẵn có / Qdrant tách riêng / kết hợp): _(điền)_

1. **Số đo** (p99, QPS tại recall ≥ 0,90, catch@1% ở cấu hình chọn, fill ở chi nhánh 1%): _(điền)_
2. **Cô lập chi nhánh** (cơ chế, đường rò đã kiểm thử, rủi ro còn lại): _(điền)_
3. **Dữ liệu nhạy cảm và quyền xoá** (dẫn đúng điều, khoản; cơ chế xoá theo `customer_id`; `erasure_lag_p99_s` so với thời hạn; VACUUM và optimizer; khi nào được giữ lại hồ sơ và vector nằm ở đâu): _(điền)_
4. **Vận hành theo TT 09/2020** (cấp độ hệ thống, loại thông tin và mã hoá khi lưu, sao lưu và khôi phục, log, tài khoản dịch vụ; thêm một hệ thống thì phải làm thêm gì): _(điền)_
5. **Rollback** (cách quay lại và thời gian): _(điền)_
6. **Giới hạn của bằng chứng**: _(điền)_

## Ghi chú dùng AI

Công cụ đã dùng, dùng vào việc gì, phần nào bạn tự kiểm lại bằng số đo: _(điền)_
