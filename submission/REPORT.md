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

Điều kiện đo: các lệnh Phần B chạy liên tục 22:00–22:12 cùng một phiên; trên máy lúc đó có ứng dụng khác chạy nền (Roblox, trình duyệt, Discord), CPU toàn máy bận ~41%. So sánh giữa các cấu hình trong cùng phiên vẫn công bằng; số tuyệt đối thấp hơn phiên `ramp` (Phần A).

**B1.** Bảng cấu hình (`results/sweep.csv`, 8 client, 8 s mỗi điểm; dung lượng/RAM/build lấy từ các cột `size_mb`, `mem_mb`, `build_s`). Đồ thị: `results/pareto.png`.

| engine | `--opt` | build (s) | dung lượng (MB) | RAM (MB) | `--set` rẻ nhất đạt recall ≥ 0,90 | recall | QPS | p99 8 client (ms) | lỗi |
|---|---|---:|---:|---:|---|---:|---:|---:|---:|
| `pg-hnsw` | mặc định (`""`) | 68,4 | 371,1 | 883,9 | `ef_search=20` | 0,9016 | 3 036,5 | 6,84 | 0 |
| `pg-vchordrq` | mặc định (`""`) | 12,2 | 394,4 | 873,3 | `probes=10` | 0,9034 | 1 670,2 | 12,66 | 0 |
| `qd-int8` | mặc định (`""`) | 7,0 | 402,0 | 720,1 | `ef=32` | 0,9013 | 2 687,1 | 8,45 | 8 |

Toàn bộ điểm sweep (để đọc đường cong):

| engine | `--set` | recall | QPS (8 client) | p99 8 client (ms) | p99 1 client (ms) | srvCPU | lỗi |
|---|---|---:|---:|---:|---:|---:|---:|
| `pg-hnsw` | `ef_search=10` | 0,8216 | 2 900,6 | 9,48 | 57,55 | 3,86 | 0 |
| `pg-hnsw` | `ef_search=20` | 0,9016 | 3 036,5 | 6,84 | 5,53 | 4,26 | 0 |
| `pg-hnsw` | `ef_search=40` | 0,9540 | 1 607,2 | 15,82 | 4,50 | 3,84 | 0 |
| `pg-hnsw` | `ef_search=80` | 0,9774 | 974,1 | 28,53 | 6,84 | 3,80 | 0 |
| `pg-hnsw` | `ef_search=160` | 0,9902 | 666,1 | 29,79 | 9,83 | 3,93 | 0 |
| `pg-hnsw` | `ef_search=320` | 0,9946 | 396,4 | 45,97 | 14,52 | 3,86 | 0 |
| `pg-hnsw` | `ef_search=40` | 0,9540 | 1 668,4 | 13,53 | 5,64 | 3,95 | 0 |
| `pg-hnsw` | `ef_search=40` | 0,9540 | 1 674,6 | 12,96 | 4,65 | 4,06 | 0 |
| `pg-vchordrq` | `probes=1` | 0,5058 | 2 650,9 | 8,59 | 6,23 | 3,77 | 0 |
| `pg-vchordrq` | `probes=3` | 0,7376 | 2 176,1 | 9,99 | 4,45 | 3,92 | 0 |
| `pg-vchordrq` | `probes=5` | 0,8229 | 1 837,4 | 11,87 | 5,32 | 4,02 | 0 |
| `pg-vchordrq` | `probes=10` | 0,9034 | 1 670,2 | 12,66 | 5,08 | 4,14 | 0 |
| `pg-vchordrq` | `probes=20` | 0,9553 | 1 321,8 | 12,49 | 7,08 | 4,04 | 0 |
| `pg-vchordrq` | `probes=40` | 0,9842 | 850,6 | 20,68 | 9,06 | 4,01 | 0 |
| `pg-vchordrq` | `probes=80` | 0,9957 | 648,8 | 26,35 | 13,28 | 3,90 | 0 |
| `qd-int8` | `ef=16` | 0,8517 | 3 058,1 | 6,75 | 3,77 | 2,81 | 2 |
| `qd-int8` | `ef=32` | 0,9013 | 2 687,1 | 8,45 | 3,67 | 2,75 | 8 |
| `qd-int8` | `ef=64` | 0,9518 | 2 703,0 | 6,93 | 3,03 | 2,95 | 2 |
| `qd-int8` | `ef=128` | 0,9756 | 1 926,6 | 12,07 | 4,46 | 2,85 | 0 |
| `qd-int8` | `ef=256` | 0,9858 | 1 343,2 | 12,74 | 8,95 | 2,61 | 8 |

Ghi chú cột lỗi của `qd-int8`: lỗi là client khởi động trễ hơn cửa sổ đo (máy đang bận); client vẫn chạy tiếp nên QPS vẫn đo được. _(điền)_ <!-- giữ ghi chú này hay giải thích thêm -->

VectorChord so với HNSW: build 12,2 s so với 68,4 s, tức nhanh hơn ≈ 5,6 lần; index 394,4 MB so với 371,1 MB. Cái giá phải trả: _(điền)_ <!-- so QPS và p99 tại recall ≥ 0,90 ở bảng trên; vì sao IVF + RaBitQ build nhanh -->

`halfvec`: không đo (`pg-halfvec` là tuỳ chọn). _(điền)_ <!-- nếu muốn: lý thuyết float16 = 2 byte/chiều so với 4 byte → dung lượng vector giảm một nửa -->

**B2.** Ba lần chạy cùng điểm `pg-hnsw`, `ef_search=40` (`results/sweep.csv`, 3 dòng `ef_search=40`):

| lần | QPS | recall | p99 8 client (ms) |
|---:|---:|---:|---:|
| 1 | 1 607,2 | 0,9540 | 15,82 |
| 2 | 1 668,4 | 0,9540 | 13,53 |
| 3 | 1 674,6 | 0,9540 | 12,96 |

QPS trung bình 1 650,1; chênh max − min = 67,4 (≈ 4,1% trung bình). Recall giống hệt cả 3 lần (đồ thị không đổi, chỉ đo lại).
Khác phiên: cùng `pg-hnsw` `ef_search=40` 8 client, phiên `ramp` chiều (`results/ramp.csv`) đạt 2 990,0 và 3 013,7 QPS, gần gấp đôi phiên sweep tối.

Khác biệt tối thiểu đáng tin giữa hai cấu hình: _(điền)_ <!-- dựa vào dao động trong phiên (~4%) và giữa phiên (~2 lần) -->

**B3.** Bảng PaySim (`results/fraud.csv`; bộ nhớ 70 119 dòng, 9 526 truy vấn trong đó 4 526 gian lận, k = 10, 1 client). Mỗi lệnh `fraud --index hnsw` build lại đồ thị; “lần” là lần build.

| index | tham số build | lần | `--set` | recall@k | fill | catch@1% | AUC | p99 (ms) |
|---|---|---:|---|---:|---:|---:|---:|---:|
| none | `-` | 1 | `exact` | 1,0000 | 1,0000 | 0,8915 | 0,9796 | 19,59 |
| hnsw | `m=16,ef_construction=64` | 1 | `hnsw.ef_search=5` | 0,4764 | 0,5005 | 0,8617 | 0,9631 | 1,31 |
| hnsw | `m=16,ef_construction=64` | 1 | `hnsw.ef_search=10` | 0,9478 | 1,0000 | 0,8582 | 0,9745 | 1,32 |
| hnsw | `m=16,ef_construction=64` | 1 | `hnsw.ef_search=20` | 0,9517 | 1,0000 | 0,8615 | 0,9756 | 1,21 |
| hnsw | `m=16,ef_construction=64` | 1 | `hnsw.ef_search=40` | 0,9562 | 1,0000 | 0,8612 | 0,9760 | 1,39 |
| hnsw | `m=16,ef_construction=64` | 1 | `hnsw.ef_search=100` | 0,9667 | 1,0000 | 0,8692 | 0,9772 | 1,61 |
| hnsw | `m=16,ef_construction=64` | 2 | `hnsw.ef_search=5` | 0,4821 | 0,5006 | 0,8714 | 0,9656 | 1,22 |
| hnsw | `m=16,ef_construction=64` | 2 | `hnsw.ef_search=10` | 0,9638 | 1,0000 | 0,8849 | 0,9788 | 1,26 |
| hnsw | `m=16,ef_construction=64` | 2 | `hnsw.ef_search=20` | 0,9693 | 1,0000 | 0,8856 | 0,9791 | 1,41 |
| hnsw | `m=16,ef_construction=64` | 2 | `hnsw.ef_search=40` | 0,9751 | 1,0000 | 0,8871 | 0,9793 | 1,39 |
| hnsw | `m=16,ef_construction=64` | 2 | `hnsw.ef_search=100` | 0,9788 | 1,0000 | 0,8902 | 0,9795 | 1,62 |
| hnsw | `m=4,ef_construction=16` | 1 | `hnsw.ef_search=5` | 0,4491 | 0,5006 | 0,8524 | 0,9631 | 1,17 |
| hnsw | `m=4,ef_construction=16` | 1 | `hnsw.ef_search=10` | 0,8331 | 1,0000 | 0,8646 | 0,9754 | 1,12 |
| hnsw | `m=4,ef_construction=16` | 1 | `hnsw.ef_search=20` | 0,8489 | 1,0000 | 0,8738 | 0,9775 | 1,11 |
| hnsw | `m=4,ef_construction=16` | 1 | `hnsw.ef_search=40` | 0,8618 | 1,0000 | 0,8805 | 0,9780 | 1,27 |
| hnsw | `m=4,ef_construction=16` | 2 | `hnsw.ef_search=5` | 0,3894 | 0,5001 | 0,8418 | 0,9576 | 1,10 |
| hnsw | `m=4,ef_construction=16` | 2 | `hnsw.ef_search=10` | 0,7083 | 1,0000 | 0,8509 | 0,9750 | 1,18 |
| hnsw | `m=4,ef_construction=16` | 2 | `hnsw.ef_search=20` | 0,7277 | 1,0000 | 0,8544 | 0,9773 | 1,16 |
| hnsw | `m=4,ef_construction=16` | 2 | `hnsw.ef_search=40` | 0,7451 | 1,0000 | 0,8584 | 0,9784 | 1,32 |
| ivfflat | `lists=265` | 1 | `ivfflat.probes=1` | 0,8783 | 0,9996 | 0,8871 | 0,9779 | 1,19 |
| ivfflat | `lists=265` | 1 | `ivfflat.probes=2` | 0,9789 | 1,0000 | 0,8915 | 0,9794 | 1,39 |
| ivfflat | `lists=265` | 1 | `ivfflat.probes=4` | 0,9986 | 1,0000 | 0,8915 | 0,9796 | 1,79 |
| ivfflat | `lists=265` | 1 | `ivfflat.probes=8` | 1,0000 | 1,0000 | 0,8915 | 0,9796 | 2,85 |
| ivfflat | `lists=265` | 1 | `ivfflat.probes=32` | 1,0000 | 1,0000 | 0,8915 | 0,9796 | 6,13 |

- **B3a.** Các dòng có `fill` < 1: `lists=265` `ivfflat.probes=1` fill 0,9996; `m=16,ef_construction=64` `hnsw.ef_search=5` fill 0,5005; `m=16,ef_construction=64` `hnsw.ef_search=5` fill 0,5006; `m=4,ef_construction=16` `hnsw.ef_search=5` fill 0,5001; `m=4,ef_construction=16` `hnsw.ef_search=5` fill 0,5006. Lệnh chạy xong bình thường, không có exception (log `fraud` không báo lỗi). Vì sao index trả về ít hơn k = 10 dòng: _(điền)_. Metric production để phát hiện: _(điền)_
- **B3b.** So với exact (recall 1,0000, catch@1% 0,8915):

  | cấu hình | lần | recall | giảm recall | catch@1% | giảm catch |
  |---|---:|---:|---:|---:|---:|
  | (i) m=16, `ef_search=5` | 1 | 0,4764 | 0,5236 | 0,8617 | 0,0298 |
  | (i) m=16, `ef_search=5` | 2 | 0,4821 | 0,5179 | 0,8714 | 0,0201 |
  | (ii) m=4, `ef_search=10` | 1 | 0,8331 | 0,1669 | 0,8646 | 0,0269 |
  | (ii) m=4, `ef_search=10` | 2 | 0,7083 | 0,2917 | 0,8509 | 0,0406 |
  | (ii) m=4, `ef_search=40` | 1 | 0,8618 | 0,1382 | 0,8805 | 0,0110 |
  | (ii) m=4, `ef_search=40` | 2 | 0,7451 | 0,2549 | 0,8584 | 0,0331 |
  | tham chiếu m=16, `ef_search=40` | 1 | 0,9562 | 0,0438 | 0,8612 | 0,0303 |
  | tham chiếu m=16, `ef_search=40` | 2 | 0,9751 | 0,0249 | 0,8871 | 0,0044 |

  Chênh giữa 2 lần build cùng cấu hình m=16 `ef_search=40`: catch@1% 0,8612 so với 0,8871. Hai cách làm recall giảm có làm catch giảm như nhau không, và cơ chế: _(điền)_. Đặt SLO trên recall, catch@FPR hay cả hai: _(điền)_
- **B3c.** Exact p99 = 19,59 ms (Phần A2); ANN HNSW m=16 p99 ≈ 1,2–1,6 ms, IVFFlat `probes=2` p99 = 1,39 ms (catch@1% = 0,8915, bằng exact). Ở 100 triệu giao dịch, exact ước lượng ≈ 27,93 s (Phần A2). ANN mua được gì: _(điền)_
- **B3d.** Tỉ lệ gian lận PaySim theo tuần (`data/paysim/paysim-stats.json`): tuần 0: 0,00225, tuần 1: 0,00149, tuần 2: 0,00335, tuần 3: 0,01881, tuần 4: 0,02815. Bộ nhớ là giao dịch tới step ≤ 327 (tuần = step // 168, đánh số từ 0, nên step 327 nằm cuối tuần 1); truy vấn là giao dịch sau đó. Điều gì xảy ra với catch khi hồ sơ gian lận trong bộ nhớ “già” đi, và liên hệ luật độ tươi 2 s ở Phần D: _(điền)_

## Phần C: lọc theo chi nhánh và RLS

Bảng Phần C (`results/branch.csv`; 180 000 giao dịch, 300 truy vấn, k = 10, `ef_search` = 40, 1 client):

| chi nhánh (tỉ lệ) | chế độ | fill | recall | p50 (ms) | p99 (ms) | `foreign_rows` | `plan` |
|---|---|---:|---:|---:|---:|---:|---|
| 1 (9,78%) | `post-filter` | 0,39 | 0,3673 | 0,98 | 1,34 | 0 | HNSW index scan |
| 1 (9,78%) | `iterative-strict` | 1,00 | 0,9287 | 1,23 | 9,15 | 0 | HNSW index scan |
| 1 (9,78%) | `iterative-relaxed` | 1,00 | 0,9410 | 1,47 | 2,59 | 0 | HNSW index scan |
| 1 (9,78%) | `exact-btree` | 1,00 | 1,0000 | 10,38 | 14,13 | 0 | btree bitmap + sort |
| 1 (9,78%) | `rls` | 0,39 | 0,3673 | 3,35 | 5,17 | 0 | HNSW index scan |
| 1 (9,78%) | `rls-iterative` | 1,00 | 0,9287 | 3,58 | 14,31 | 0 | HNSW index scan |
| 1 (9,78%) | `qdrant` | 1,00 | 0,9930 | 3,17 | 5,59 | 0 | qdrant filtered HNSW: 17605 points match, full_scan_threshold ~2560 vectors |
| 18 (1,04%) | `post-filter` | 0,05 | 0,0443 | 0,99 | 2,08 | 0 | HNSW index scan |
| 18 (1,04%) | `iterative-strict` | 1,00 | 0,9197 | 4,66 | 21,19 | 0 | HNSW index scan |
| 18 (1,04%) | `iterative-relaxed` | 1,00 | 0,9730 | 4,52 | 8,35 | 0 | HNSW index scan |
| 18 (1,04%) | `exact-btree` | 1,00 | 1,0000 | 2,68 | 4,04 | 0 | btree bitmap + sort |
| 18 (1,04%) | `rls` | 0,05 | 0,0443 | 3,37 | 4,73 | 0 | HNSW index scan |
| 18 (1,04%) | `rls-iterative` | 1,00 | 0,9197 | 7,02 | 20,27 | 0 | HNSW index scan |
| 18 (1,04%) | `qdrant` | 1,00 | 1,0000 | 2,03 | 3,36 | 0 | qdrant payload-index scan (exact): 1864 points match, full_scan_threshold ~2560 vectors |
| 95 (0,20%) | `post-filter` | 1,00 | 1,0000 | 0,95 | 1,31 | 0 | btree bitmap + sort |
| 95 (0,20%) | `iterative-strict` | 1,00 | 1,0000 | 0,94 | 1,37 | 0 | btree bitmap + sort |
| 95 (0,20%) | `iterative-relaxed` | 1,00 | 1,0000 | 0,97 | 1,28 | 0 | btree bitmap + sort |
| 95 (0,20%) | `exact-btree` | 1,00 | 1,0000 | 1,02 | 2,02 | 0 | btree bitmap + sort |
| 95 (0,20%) | `rls` | 1,00 | 1,0000 | 3,57 | 4,84 | 0 | btree bitmap + sort |
| 95 (0,20%) | `rls-iterative` | 1,00 | 1,0000 | 3,49 | 4,89 | 0 | btree bitmap + sort |
| 95 (0,20%) | `qdrant` | 1,00 | 1,0000 | 1,83 | 3,66 | 0 | qdrant payload-index scan (exact): 358 points match, full_scan_threshold ~2560 vectors |

- **C1.** Fill kỳ vọng của `post-filter`/`rls` = min(1; `ef_search` × tỉ lệ chi nhánh / k) = min(1; 40 × tỉ lệ / 10):

  | chi nhánh | tỉ lệ | 40 × tỉ lệ (số ứng viên đúng chi nhánh) | fill kỳ vọng | fill đo `post-filter` | fill đo `rls` | `plan` |
  |---|---:|---:|---:|---:|---:|---|
  | 1 | 9,78% | 3,91 | 0,39 | 0,39 | 0,39 | HNSW index scan |
  | 18 | 1,04% | 0,42 | 0,04 | 0,05 | 0,05 | HNSW index scan |
  | 95 | 0,20% | 0,08 | 0,01 | 1,00 | 1,00 | btree bitmap + sort |

  Mọi dòng `foreign_rows` = 0. Một giao dịch viên ở chi nhánh 1% sẽ thấy gì: _(điền)_. Vì sao kiểm thử chỉ đếm “0 dòng chi nhánh khác” có thể báo đạt dù hệ thống đang hỏng: _(điền)_
- **C2.** Chi nhánh nhỏ nhất (95, 0,20%): mọi chế độ Postgres có `plan` = `btree bitmap + sort`, recall 1,0000. Chi nhánh 10% (1): `exact-btree` p99 = 14,13 ms (p50 10,38 ms) so với `iterative-relaxed` p99 = 2,59 ms. Chi nhánh 1% (18): `exact-btree` p99 = 4,04 ms. Vì sao planner chọn đường đó và recall như đo: _(điền)_. Luật chọn đường theo kích thước chi nhánh: _(điền)_
- **C3.** `iterative-strict` so với `iterative-relaxed`: chi nhánh 10% recall 0,9287 / p99 9,15 ms so với 0,9410 / 2,59 ms; chi nhánh 1% recall 0,9197 / p99 21,19 ms so với 0,9730 / 8,35 ms. Cái gì đổi lấy cái gì, vì sao relaxed phải sắp xếp lại bên ngoài (CTE `MATERIALIZED`), điều gì xảy ra nếu quên: _(điền)_
- **C4.** Kết quả `leak` (`results/leak-20261207-221215.json`; truy vấn với chi nhánh 1% = 18, chi nhánh khác = 10%):

  | phép thử | số dòng thấy | dòng chi nhánh khác | đúng kỳ vọng | ghi chú của lab | ý nghĩa |
  |---|---:|---:|---|---|---|
  | analyst + SET LOCAL branch | 1864 | 0 | có | đường an toàn | _(điền)_ |
  | analyst, quên đặt branch | 0 | 0 | có | fail-closed: không có ngữ cảnh -> 0 dòng | _(điền)_ |
  | pool: request trước SET (session), request sau quên | 17605 | 17605 | có | rò chéo chi nhánh: ngữ cảnh của request trước còn trên connection | _(điền)_ |
  | view của superuser (security_invoker=false) | 180000 | 178136 | có | view chạy bằng quyền owner -> bỏ qua RLS | _(điền)_ |
  | view security_invoker=true | 1864 | 0 | có | sửa: view chạy bằng quyền người gọi | _(điền)_ |
  | hàm SECURITY DEFINER (top-k) | 10 | 8 | có | hàm chạy bằng quyền owner -> top-k toàn ngân hàng | _(điền)_ |
  | hàm SECURITY INVOKER (top-k) | 2 | 0 | có | sửa: mặc định INVOKER | _(điền)_ |
  | role BYPASSRLS (etl_job) | 180000 | 178136 | có | đúng thiết kế cho ETL, nhưng phải nằm trong danh sách audit | _(điền)_ |

  Cách sửa và kiểm thử CI cho 4 đường lách (`docs/GUIDE.md` mục 2.4):

  | đường lách | phép thử lộ ra | cách sửa | kiểm thử CI (lời hoặc SQL) |
  |---|---|---|---|
  | 1. Connection pool giữ `SET` mức session | pool: request trước SET (session), request sau quên: thấy 17605, lạ 17605 | _(điền)_ | _(điền)_ |
  | 2. View thường (chạy bằng quyền owner) | view của superuser (security_invoker=false): thấy 180000, lạ 178136 | _(điền)_ | _(điền)_ |
  | 3. Hàm `SECURITY DEFINER` | hàm SECURITY DEFINER (top-k): thấy 10, lạ 8 | _(điền)_ | _(điền)_ |
  | 4. Role `BYPASSRLS` | role BYPASSRLS (etl_job): thấy 180000, lạ 178136 | _(điền)_ | _(điền)_ |

- **C5.** Cột `plan` của Qdrant: chi nhánh 10% → `qdrant filtered HNSW: 17605 points match, full_scan_threshold ~2560 vectors` (recall 0,9930); chi nhánh 1% → `qdrant payload-index scan (exact): 1864 points match, full_scan_threshold ~2560 vectors` (recall 1,0000); chi nhánh 0,2% → `qdrant payload-index scan (exact): 358 points match, full_scan_threshold ~2560 vectors`. `full_scan_threshold` = 100 KB ≈ 2 560 vector 10 chiều (`vlab/txstore.py`, `QD_FULL_SCAN_KB`). Vì sao exact ở chi nhánh nhỏ, xấp xỉ ở chi nhánh lớn, và giống luật C2 ra sao: _(điền)_. Ai đảm bảo filter `branch_id` luôn có trong request (cơ chế đề xuất) và cái giá: _(điền)_

## Phần D: cuộc đua giờ cao điểm

Dượt bằng `churn` (không tính lượt), cùng điều kiện với `race`: 16 client closed loop, 60 s, +50 insert/s, xoá 4 khách/s. Chạy 22:18–22:26 sau khi đã tắt ứng dụng nền nặng. Cột “đạt 6 điều kiện” tính theo đúng luật `race` trong `lab.py` (recall ≥ 0,90; p99 ≤ 25 ms; 0 lỗi; 0 ghost; insert lag p99 ≤ 2 s; write ratio ≥ 0,95). Nguồn: các tệp `results/churn-*.json`.

| tệp | engine | `--set` | QPS | p99 (ms) | recall sau churn | lỗi | ghost | insert lag p99 (s) | erasure lag p99 (s) | write ratio | đạt 6 điều kiện? | trượt |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---|
| `churn-pg-hnsw-20261207-222624.json` | `pg-hnsw` | `ef_search=40` | 2 481,4 | 18,20 | 0,9546 | 0 | 0 | 1,825 | 1,786 | 0,988 | có | - |
| `churn-pg-vchordrq-20261207-221943.json` | `pg-vchordrq` | `probes=20` | 1 583,8 | 23,20 | 0,9554 | 0 | 0 | 0,086 | 0,065 | 0,996 | có | - |
| `churn-qd-int8-20261207-222105.json` | `qd-int8` | `ef=64` | 3 309,2 | 12,77 | 0,9538 | 0 | 0 | 0,115 | 0,124 | 0,996 | có | - |
| `churn-qd-int8-20261207-222227.json` | `qd-int8` | `ef=128` | 2 415,7 | 18,31 | 0,9746 | 14 | 0 | 0,113 | 0,113 | 0,996 | không | no_errors |

Ghi chú: 14 lỗi của `qd-int8` `ef=128` đều là `client ready after the measurement window started` (client khởi động trễ hơn 3 s khởi động trên Windows), không phải lỗi truy vấn. _(điền)_ <!-- rủi ro này với lượt race của bạn -->

Cấu hình chọn để race: engine _(điền)_, `--opt` _(điền)_, `--set` _(điền)_. Lý do chọn (biên an toàn so với từng ngưỡng): _(điền)_

Các lượt race (tối đa 3; mỗi lượt ghi vào `results/race-attempts.csv`):

| lượt | engine | `--set` | QPS | p99 (ms) | recall | `slo_met` | `failed` |
|---:|---|---|---:|---:|---:|---|---|
| 1 | _(điền)_ | _(điền)_ | _(điền)_ | _(điền)_ | _(điền)_ | _(điền)_ | _(điền)_ |

Dòng leaderboard tốt nhất (`results/leaderboard.csv`) và `results/race-*.json` tương ứng: _(điền)_

`insert_lag_p99_s`: _(điền)_ · `erasure_lag_p99_s`: _(điền)_ · `write_ratio`: _(điền)_

Năm câu giải thích, mỗi câu dẫn số đo Phần A–C:
1. _(điền)_ <!-- A3: đầu gối ở conc = 8; race chạy 16 client, tức trước hay sau đầu gối; hệ quả cho p99 -->
2. _(điền)_ <!-- B1: recall và QPS của engine/`--set` chọn trong sweep (`results/sweep.csv`), biên so với recall 0,90 -->
3. _(điền)_ <!-- B2: dao động QPS ~4% trong phiên, ~2 lần giữa phiên → vì sao không chọn cấu hình sát ngưỡng -->
4. _(điền)_ <!-- độ tươi: insert lag p99 so với 2 s (bảng churn); engine nào gần ngưỡng -->
5. _(điền)_ <!-- xoá theo khách: ghost = 0, erasure lag; hoặc liên hệ catch@1% ở B3 -->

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
