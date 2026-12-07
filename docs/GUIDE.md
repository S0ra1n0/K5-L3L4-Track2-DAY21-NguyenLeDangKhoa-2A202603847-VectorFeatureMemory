# Hướng dẫn Day 21: đề bài, kiến thức nền, dữ liệu

← [README](../README.md) · Chuẩn bị máy: [SETUP](SETUP.md) · Các phần lab: [LAB](LAB.md)

Số mục giữ nguyên như bản README cũ để các tham chiếu "mục 2.4", "mục 3.1" vẫn đúng.

## 0. Đề bài từ technical lead

Giảng viên đóng vai **technical lead nền tảng dữ liệu của một ngân hàng bán lẻ** và giao việc như sau:

> Ngân hàng muốn thêm bước "tìm các giao dịch đã biết gần giống giao dịch đang chờ duyệt" vào luồng phê duyệt thẻ. Điểm gian lận tính từ nhãn của các hàng xóm gần nhất.
>
> Ràng buộc:
> 1. Cả luồng phê duyệt trả lời trong khoảng 100 ms, nên bước tra vector chỉ được dùng **p99 ≤ 25 ms**.
> 2. Ca gian lận vừa xác nhận phải tra được sau **tối đa 2 s** (insert lag p99).
> 3. Khi khách yêu cầu xoá dữ liệu, **mọi** bản ghi của khách đó phải biến mất khỏi kết quả (0 ghost).
> 4. Nhân viên chi nhánh A **không được thấy** dữ liệu của chi nhánh B.
>
> Tuần sau các bạn bảo vệ kiến trúc trước hội đồng rủi ro. Tôi không nhận "HNSW nhanh nhất" hay số của vendor. Tôi cần số đo trên máy của chúng ta.

Bài đạt điểm cao là bài chỉ ra được bằng số đo:
- recall đổi lấy bao nhiêu QPS, và bao nhiêu **tỉ lệ bắt gian lận**;
- lọc theo chi nhánh làm hỏng recall ở đâu, và cách sửa nào không làm rò dữ liệu;
- hệ thống bão hoà ở mức đồng thời nào khi vừa đọc, vừa ghi, vừa xoá.

## 1. Mục tiêu học tập

Sau buổi lab, mỗi người làm được năm việc:

1. **Suy ngân sách độ trễ** từ SLO của cả luồng xuống SLO của một thành phần, rồi kiểm bằng định luật Little.
2. **Chọn điểm vận hành trên đường cong recall–QPS** cho HNSW, IVF+RaBitQ và các kiểu nén, và giải thích bằng cơ chế.
3. **Phân biệt recall với chỉ số nghiệp vụ.** Đo xem recall thấp, vừa, cao thay đổi tỉ lệ bắt gian lận bao nhiêu.
4. **Làm tìm kiếm có lọc theo chi nhánh cho đúng.** Hiểu vì sao RLS cộng HNSW cho ít kết quả hơn k, sửa bằng iterative scan hoặc payload index, và kiểm thử được 0 rò rỉ chéo, gồm cả các đường lách RLS.
5. **Vận hành dưới ghi đồng thời.** Đo độ tươi (insert lag), xoá theo khách hàng (0 ghost) và recall trên tập dữ liệu sống.

## 2. Kiến thức nền (đọc trước 20 phút)

Ký hiệu nguồn:
- [PR]: đã qua phản biện.
- [pre]: preprint chưa phản biện.
- [blog]: bài viết thực hành của người trong ngành, chưa kiểm chứng độc lập.

Mọi con số "tác giả báo" đều chưa được tái lập trong lab này. Với bài báo, người soạn mới đọc abstract. Đường dẫn ở [mục 12](#12-nguồn).

### 2.1 Vì sao ngân hàng tra vector khi phê duyệt thẻ

- **Chấm điểm bằng hàng xóm gần nhất.** Mã hoá giao dịch thành vector feature, tìm top-k giao dịch đã gắn nhãn gần nhất, rồi chấm điểm theo nhãn và khoảng cách của chúng. Đây là hướng của VecAug [pre] và TRE (AAAI) [PR].
  - TRE cảnh báo: gộp cả những hàng xóm ở xa làm điểm bị nhiễu.
  - Lab dùng điểm = trung bình nhãn gian lận, có trọng số 1/(khoảng cách + 0,001). Hàng xóm trùng hệt (khoảng cách 0) nặng gấp khoảng 1.000 lần hàng xóm ở khoảng cách 1.
- **Ngân sách độ trễ.** Một bài phân rã ngân sách chấm điểm gian lận thời gian thực [blog] đặt cả luồng trong khoảng 100 ms và tra feature trong 20–30 ms. Quá ngân sách thì giao dịch rơi sang giám sát bất đồng bộ, và gian lận lọt qua trước khi bị phát hiện.
- **Độ tươi.** Các bài thực hành [blog] nhấn mạnh: feature cũ không báo lỗi mà cho kết quả sai một cách tự tin. Vì vậy mỗi feature cần một cam kết độ tươi công bố rõ.
  - Snowflake tự công bố độ tươi P50 < 200 ms.
  - Lab đặt 2 s để vừa với máy lớp học.

### 2.2 Ba họ index

| Họ | Ý tưởng | Núm lúc search | Engine trong lab |
|---|---|---|---|
| Graph (HNSW) | Đồ thị nhiều tầng, tìm tham lam từ tầng thưa xuống tầng dày | `ef_search` / `ef` | `pg-hnsw`, `pg-halfvec`, `qd-*`, bảng `tx_*` |
| IVF + RaBitQ | Chia thành `lists` cụm, chỉ quét `probes` cụm gần nhất, ước lượng khoảng cách bằng mã RaBitQ rồi tính lại | `probes` | `pg-vchordrq`; IVFFlat ở Phần B3 |
| IVF-PQ (IVFADC) | Như IVF, nhưng mỗi vector (phần dư so với tâm cụm) cắt thành `m` đoạn, mỗi đoạn thay bằng chỉ số codeword `nbits` bit; khoảng cách tính bất đối xứng (query giữ nguyên, base là mã) qua bảng tra | `nprobe`, `refine` (k_factor) | `faiss-ivfpq` (tuỳ chọn, B1b) |
| Nén vector | Search trên bản nén, rồi chấm lại top-k×oversampling bằng vector gốc | `rescore`, `oversampling` | `qd-int8`, `qd-turbo`, `qd-binary`, `pg-halfvec` |

Bối cảnh nghiên cứu:
- Graph index ở quy mô tỷ vector: SIGMOD 2025 [PR].
- Product Quantization / IVFADC: Jégou, Douze, Schmid, TPAMI 33(1), 2011 [PR]; thư viện FAISS (arXiv 2401.08281) [pre].
- RaBitQ (SIGMOD 2024, 2025) [PR] và TurboQuant (ICLR 2026) [PR]. Preprint "Revisiting RaBitQ and TurboQuant" [pre] báo không tái lập được một phần kết quả của TurboQuant.
- Bài CIDR 2026 [PR] chỉ ra rằng index pgvector nằm trong storage dạng page của Postgres nên chậm hơn một engine tách rời. Tác giả báo nhanh hơn 2,9–3,5× với HNSW.

**Đối chiếu với slide lý thuyết buổi 21.** Slide dùng thuật ngữ của FAISS. Trong lab, cùng khái niệm mang tên khác:

| Slide | Lab | Ghi chú |
|---|---|---|
| IVF `nlist`, `nprobe` | `lists`, `probes` (`pg-vchordrq`, IVFFlat ở B3) | Câu hỏi mở cuối slide ("nprobe bao nhiêu thì recall@10 đạt mà vẫn đúng SLA") chính là Phần B và D |
| HNSW `M`, `efConstruction`, `efSearch` | `m`, `ef_construction` / `ef_construct`, `ef_search` / `ef` | |
| PQ, rerank bằng vector đầy đủ | `faiss-ivfpq`: `m`, `nbits`, `nprobe`; rerank = `refine` (FAISS `IndexRefineFlat.k_factor`). Ngoài ra có nén vô hướng int8, binary, 4-bit (`qd-turbo`), RaBitQ, halfvec; ở Qdrant "rerank" là `rescore` + `oversampling` | Cùng ý tưởng: tìm trên bản nén, chấm lại bằng vector gốc. pgvector/VectorChord không có PQ nên IVF-PQ chạy bằng FAISS trong tiến trình |
| DiskANN | Không có trong lab | Chỉ dùng để bàn ở memo: 100K vector nằm gọn trong RAM, quy mô thật thì khác |
| recall@k so với kNN chính xác | `recall` trong `sweep`, `fraud`, `branch`, `race` | B3 thêm chỉ số nghiệp vụ `catch@1%` bên cạnh recall, không thay recall |
| Ước lượng thô chi phí exact kNN (số phép nhân, RAM, băng thông) | Câu A2 và B3c | Dùng cùng cách nhân số dòng lên để suy ra quy mô cần ANN |
| Độ trôi tâm cụm IVF, phải train lại | Gợi ý cho B3d và lựa chọn engine ở Phần D | Luồng insert trong lab cùng phân phối với dữ liệu gốc, nên lab không đo được độ trôi này |

### 2.3 Tìm kiếm có lọc: chỗ hay sai nhất

Với HNSW, pgvector **lọc sau khi quét index**:
- index trả về tối đa `hnsw.ef_search` ứng viên (mặc định 40);
- điều kiện `WHERE branch_id = …` hoặc policy RLS loại bỏ các ứng viên của chi nhánh khác.

Truy vấn **không báo lỗi** khi còn lại ít hơn k dòng. Câu C1 yêu cầu bạn tự tính số dòng kỳ vọng và so với số đo.

Các cách sửa:

| Cách | Cơ chế | Cái giá |
|---|---|---|
| `SET hnsw.iterative_scan = strict_order` (pgvector ≥ 0.8.0) | Quét tiếp index cho đến khi đủ k dòng qua bộ lọc | Thêm CPU và độ trễ. Giới hạn bởi `hnsw.max_scan_tuples` |
| `relaxed_order` | Như trên, nhưng cho phép thứ tự lệch nhẹ. Phải sắp xếp lại bằng CTE `MATERIALIZED` | Nhanh hơn strict, phải viết SQL cẩn thận |
| Để planner chọn btree theo `branch_id` rồi tính khoảng cách chính xác | Chi nhánh nhỏ thì quét hết chi nhánh rẻ hơn dùng ANN | Chi nhánh lớn thì chậm |
| Qdrant: payload index trên `branch_id`, tạo **trước** khi nạp | Lọc ngay trong lúc duyệt đồ thị HNSW (filterable HNSW); nếu số điểm khớp filter dưới `full_scan_threshold` thì quét payload index, tức là exact | Thêm một hệ thống phải vận hành và đạt chuẩn an toàn |

Tài liệu: README pgvector, mục *Filtering* và *Iterative Index Scans*; tài liệu Qdrant về *payload index*.

### 2.4 RLS: cách cô lập chi nhánh, và các đường lách

Row-Level Security của Postgres gắn policy vào bảng:

```sql
ALTER TABLE tx_branch ENABLE ROW LEVEL SECURITY;
ALTER TABLE tx_branch FORCE ROW LEVEL SECURITY;        -- áp cả cho owner
CREATE POLICY branch_isolation ON tx_branch FOR SELECT
  USING (branch_id = nullif(current_setting('app.branch_id', true), '')::int);
```

- **Fail-closed.** Nếu quên đặt `app.branch_id` thì truy vấn trả về 0 dòng, không trả về toàn bộ bảng.
- **Bốn đường lách RLS mà lab kiểm thử**, theo bài walkthrough pgvector-RLS [blog] và Render [blog]:
  1. **Connection pool.** `SET app.branch_id` ở mức session còn bám trên connection. Request sau mượn lại connection đó và đọc dữ liệu của chi nhánh trước.
  2. **View thường.** View chạy bằng quyền của owner, nên bỏ qua RLS nếu owner là superuser hoặc có BYPASSRLS.
  3. **Hàm `SECURITY DEFINER`.** Hàm chạy bằng quyền owner, nên trả về top-k của toàn ngân hàng.
  4. **Role `BYPASSRLS`.** Cần cho ETL, nhưng role đó phải nằm trong danh sách audit.
- **Superuser luôn bỏ qua RLS, kể cả khi đã `FORCE`.** Ứng dụng phải chạy bằng role thường (`analyst`, NOBYPASSRLS).
- **RLS không sửa recall.** Policy RLS cũng chỉ là một bộ lọc sau index, nên gặp đúng vấn đề ở mục 2.3.

### 2.5 Pháp lý và vận hành

Đã chuyển sang [LEGAL_NOTES](LEGAL_NOTES.md): Luật 91/2025/QH15, Nghị định 356/2025/NĐ-CP, Thông tư 09/2020/TT-NHNN và câu hỏi kiến trúc cho memo Phần E.

### 2.6 Phục vụ dưới tải

- **Closed loop:** `conc ≈ QPS × latency trung bình` (định luật Little).
  - Trước đầu gối: tăng client thì QPS tăng.
  - Sau đầu gối: chỉ có latency tăng.
- Closed loop đánh giá đuôi thấp hơn thực tế, vì khi server chậm thì client tự gửi chậm lại (coordinated omission).
- Ghi vào phần giới hạn của báo cáo: luồng giao dịch thẻ thật là open loop.

## 3. Dữ liệu: ba tầng, ba câu hỏi

Một tech lead không thử mọi thứ trên một bộ dữ liệu. Lab dùng ba bộ, mỗi bộ trả lời một câu hỏi khác:

| Tầng | Bộ dữ liệu | Câu hỏi | Dùng ở |
|---|---|---|---|
| **C: neo thực tế** | **PaySim**, tập con 100 000 hàng | Recall của index đổi thành tỉ lệ bắt gian lận bao nhiêu? | Phần A, B3 |
| **B: bộ sinh có hiệu chỉnh** | 200 000 giao dịch sinh bằng code, seed cố định, tham số lấy từ tập con PaySim | Lọc theo chi nhánh có giữ được recall không? Có rò dữ liệu không? | Phần C |
| **A: thử độ khó** | **Cohere 100K** (768 chiều) của VectorDBBench, metadata ngân hàng gán giả lập | Cấu hình index nào chịu được 16 client cộng ghi cộng xoá mà vẫn đạt SLO? | Phần B, D |

**PaySim** (Lopez-Rojas, Elmir, Axelsson 2016), xem [data/README.md](../data/README.md):
- bản gốc có 6 362 620 giao dịch mô phỏng mobile money, 8 213 ca gian lận, giấy phép **CC-BY-SA-4.0**;
- gian lận chỉ xuất hiện ở hai loại TRANSFER và CASH_OUT;
- tỉ lệ gian lận trôi mạnh theo tuần;
- tập con phát cho học viên có 100 000 hàng: toàn bộ ca gian lận cộng giao dịch hợp lệ lấy mẫu, kèm trọng số để quy về tỉ lệ thật.

**Bộ sinh (tầng B):**
- 100 chi nhánh phân bố Zipf (chi nhánh lớn nhất ~19%, nhỏ nhất ~0,2%);
- có `customer_id` và feature velocity 24 giờ;
- `bank-prepare` in số kiểm độ trung thực so với PaySim (tỉ lệ gian lận, thống kê KS của log số tiền). Ghi các số này vào báo cáo.

**Cohere 100K:**
- **vector là đoạn văn Wikipedia, không phải giao dịch.** Chỉ dùng làm proxy độ khó cho ANN;
- khách hàng là một cách nhóm id cố định, trung bình ~2,9 dòng mỗi khách.

### 3.1 Feature: bẫy rò nhãn (đã gặp khi soạn lab)

Bản đầu có dùng các feature *sau giao dịch*: `newbalanceOrig`, `newbalanceDest` và các phần dư `err_*`. Kết quả là kNN chính xác đạt catch = 1,0 và AUC = 1,0. Nguyên nhân: các feature này tái tạo đúng luật sinh nhãn gian lận của PaySim.

Bộ phê duyệt thật không biết số dư *sau* khi giao dịch hoàn tất. Vì vậy lab chỉ giữ 10 feature *trước giao dịch*:
- loại giao dịch;
- log số tiền, log số dư trước của người gửi, log tỉ lệ số tiền / số dư;
- cờ "rút cạn tài khoản";
- log số dư trước của người nhận, cờ người nhận có số dư 0;
- giờ trong ngày (sin, cos);
- log velocity 24 giờ.

Sau khi sửa, catch và AUC đều dưới 1, và bài toán không còn tầm thường. Nếu bạn thấy catch = 1,0, hãy nghi ngờ trước khi ăn mừng.

## 12. Nguồn

**Bối cảnh ngân hàng**
- Real-time fraud scoring in banking: latency budget and architecture [blog]: https://bi-art.com.tr/en/blog/real-time-fraud-scoring-in-banking-latency-budget-and-architecture
- Inside a real-time fraud detection system [blog]: https://www.samodongo.com/articles/inside-a-real-time-fraud-detection-system
- Snowflake, modern fraud detection platform (số tự công bố): https://www.snowflake.com/en/blog/modern-fraud-detection-platform-online-ml/
- VecAug [pre]: https://arxiv.org/html/2408.00513
- TRE, AAAI [PR]: https://ojs.aaai.org/index.php/AAAI/article/download/33359/35514

**Dữ liệu**
- PaySim: Lopez-Rojas, Elmir, Axelsson (2016), CC-BY-SA-4.0. Kaggle: https://www.kaggle.com/datasets/ealaxi/paysim1 · bản mirror HF dùng khi soạn lab: https://huggingface.co/datasets/kohdified/synthetic-financial-data
- IBM AMLworld, NeurIPS 2023 Datasets & Benchmarks [PR]: bài đọc thêm về mẫu đồ thị rửa tiền; lab không dùng: https://proceedings.neurips.cc/paper_files/paper/2023/file/5f38404edff6f3f642d6fa5892479c42-Paper-Datasets_and_Benchmarks.pdf
- Cohere 100K, VectorDBBench: https://github.com/zilliztech/VectorDBBench

**Pháp lý (đọc bản chính thức; số điều ở [LEGAL_NOTES](LEGAL_NOTES.md))**
- NĐ 13/2023 hết hiệu lực từ 01/01/2026: https://thuvienphapluat.vn/chinh-sach-phap-luat-moi/vn/ho-tro-phap-luat/chinh-sach-moi/102230/nghi-dinh-13-2023-nd-cp-ve-bao-ve-du-lieu-ca-nhan-het-hieu-luc-tu-01-01-2026
- Luật BVDLCN 91/2025/QH15 (thông qua 26/6/2025, hiệu lực 01/01/2026), NĐ 356/2025/NĐ-CP (hiệu lực 01/01/2026): Hệ thống văn bản Chính phủ, https://chinhphu.vn/?pageid=27160&docid=214590&classid=1&typegroupid=3 (người soạn đọc bản PDF ký số và bản DOCX của nghị định tải từ cổng này)
- Thông tư 09/2020/TT-NHNN: người soạn đọc nguyên văn bản .doc; chưa kiểm tra văn bản sửa đổi. Trang tra cứu: https://thuvienphapluat.vn/van-ban/Tien-te-Ngan-hang/Thong-tu-09-2020-TT-NHNN-an-toan-he-thong-thong-tin-trong-hoat-dong-ngan-hang-455885.aspx

**Lọc và RLS**
- pgvector, mục Filtering và Iterative Index Scans: https://github.com/pgvector/pgvector
- pgvector + RLS walkthrough [blog]: https://techtoknoow.blogspot.com/2026/10/blog-post.html
- Multi-tenant RAG với PostgreSQL/pgvector, Render [blog]: https://render.com/articles/multi-tenant-rag-postgresql-pgvector
- PostgreSQL, Row Security Policies: https://www.postgresql.org/docs/current/ddl-rowsecurity.html
- Qdrant, payload index và filtering: https://qdrant.tech/documentation/concepts/indexing/

**Index và phục vụ**
- Jégou et al., Product Quantization for Nearest Neighbor Search [PR]: https://doi.org/10.1109/TPAMI.2010.57
- The Faiss library [pre]: https://arxiv.org/abs/2401.08281 · FAISS wiki, IndexRefineFlat: https://github.com/facebookresearch/faiss/wiki/Pre--and-post-processing
- Survey of Vector DBMS, VLDB Journal 2024 [PR]: https://arxiv.org/abs/2310.14021
- Graph-Based Vector Search: An Experimental Evaluation, SIGMOD 2025 [PR]: https://arxiv.org/pdf/2502.05575
- Big-ANN NeurIPS'23 [PR]: https://arxiv.org/abs/2409.17424
- Fast Vector Search in PostgreSQL: A Decoupled Approach, CIDR 2026 [PR]: https://www.vldb.org/cidrdb/papers/2026/p2-liu.pdf
- RaBitQ / Extended RaBitQ [PR]: https://github.com/VectorDB-NTU/Extended-RaBitQ · Revisiting RaBitQ and TurboQuant [pre]: https://arxiv.org/abs/2604.19528
- VectorChord: https://docs.vectorchord.ai · Qdrant quantization: https://qdrant.tech/documentation/guides/quantization/

Ghi chú về bằng chứng:
- Bài báo: người soạn mới đọc abstract.
- Pháp lý: đã đọc nguyên văn Luật 91/2025/QH15 (toàn văn) và Nghị định 356/2025/NĐ-CP (các Điều 4, 5, 8, 9, 42). Thông tư 09/2020/TT-NHNN đã đọc nguyên văn các Điều 4, 5, 8, 20–22, 26, 28, 30, 37–42, 49–52 và 56, nhưng chưa kiểm tra văn bản sửa đổi hay thay thế. [LEGAL_NOTES](LEGAL_NOTES.md) là tóm tắt của người soạn, không phải tư vấn pháp lý; memo dẫn theo bản chính thức.
- Các số "tác giả báo" và số vendor chưa được tái lập trong lab này.
- README và thư mục `docs/` không chứa số tham chiếu. Số tham chiếu của người soạn đo trên máy soạn lab, ngày 06/12/2026, và chỉ dùng để chấm.
