<p align="center">
  <img src="docs/assets/hero.svg" alt="Tra giao dịch tương tự trong luồng phê duyệt thẻ · Track 2 · Ngày 21" width="100%">
</p>

<p align="center">
  <img alt="Python" src="https://img.shields.io/badge/python-3.11%E2%80%933.13-2e548a?style=flat-square">
  <img alt="Buổi" src="https://img.shields.io/badge/bu%E1%BB%95i-150%E2%80%B2-1a3355?style=flat-square">
  <img alt="Dữ liệu" src="https://img.shields.io/badge/data-PaySim%20%C2%B7%20Cohere%20100K-2f8f5b?style=flat-square">
  <img alt="Track" src="https://img.shields.io/badge/AI20K-Track%202%20%C2%B7%20Day%2021-667085?style=flat-square">
</p>

<h3 align="center">Tra giao dịch tương tự có kịp 25 ms không,<br><em>và chi nhánh A có thấy dữ liệu chi nhánh B không?</em></h3>

---

> **Dữ liệu mô phỏng.** PaySim là dữ liệu giao dịch mô phỏng (CC-BY-SA-4.0). Bộ sinh chi nhánh là dữ liệu tổng hợp. Cohere 100K là vector đoạn văn Wikipedia, chỉ dùng làm proxy độ khó. Không có dữ liệu khách hàng thật nào trong lab. Luật 91/2025/QH15, Nghị định 356/2025/NĐ-CP và Thông tư 09/2020/TT-NHNN là văn bản có thật, được diễn giải ngắn trong [LEGAL_NOTES](docs/LEGAL_NOTES.md).

Một ngân hàng bán lẻ muốn thêm bước "tìm các giao dịch đã biết gần giống giao dịch đang chờ duyệt" vào luồng phê duyệt thẻ, rồi tính điểm gian lận từ nhãn của các hàng xóm gần nhất. Bước này có bốn ràng buộc: **p99 ≤ 25 ms**, ca gian lận vừa xác nhận tra được sau **tối đa 2 s**, khách yêu cầu xoá thì **0 ghost**, và chi nhánh A **không thấy** dữ liệu chi nhánh B. Giảng viên đóng vai technical lead và không nhận "HNSW nhanh nhất" hay số của vendor. Bạn đo trên máy mình: chia ngân sách độ trễ, vẽ đường cong recall–QPS cho pgvector, VectorChord và Qdrant, đo recall đổi lấy bao nhiêu tỉ lệ bắt gian lận, kiểm lọc theo chi nhánh và RLS bằng 8 phép thử rò rỉ, rồi đua dưới tải đọc, ghi và xoá đồng thời. Đề bài đầy đủ ở [GUIDE](docs/GUIDE.md).

**Hình thức:** bài cá nhân, 150 phút trên lớp. Cài đặt và CP0 làm trước buổi (~45 phút máy chạy). Memo Phần E hoàn thiện ở nhà. [Xem các mốc và lệnh tự kiểm](CHECKPOINTS.md).

**Dành cho ai:** đã quen Python, SQL (JOIN, `EXPLAIN`) và Docker ở mức chạy `docker compose`. Cần Docker Compose v2, khoảng 6 GB RAM trống và 8 lõi CPU; máy 4–7 lõi dùng `compose.small.yaml`. Không cần key hay tài khoản đám mây.

**Sau buổi học bạn làm được:**
- **suy ngân sách độ trễ** từ SLO của cả luồng xuống SLO của một thành phần, rồi kiểm bằng định luật Little;
- **chọn điểm vận hành trên đường cong recall–QPS** cho HNSW, IVF + RaBitQ, IVF-PQ và các kiểu nén, và giải thích bằng cơ chế;
- **phân biệt recall với chỉ số nghiệp vụ**: đo recall thấp, vừa, cao thay đổi tỉ lệ bắt gian lận bao nhiêu;
- **làm tìm kiếm có lọc theo chi nhánh cho đúng**: hiểu vì sao RLS cộng HNSW trả ít hơn k kết quả, sửa bằng iterative scan hoặc payload index, và kiểm thử 0 rò rỉ chéo kể cả các đường lách RLS;
- **vận hành dưới ghi đồng thời**: đo insert lag, xoá theo khách hàng (0 ghost) và recall trên tập dữ liệu sống.

## Trước buổi học

Ba bước dưới đây là bản rút gọn. Bản đầy đủ (bảng phiên bản, tải tay, máy dưới 8 lõi) ở [SETUP](docs/SETUP.md). Các script nhắc "README mục 4" là trang đó.

1. **Dữ liệu** (~510 MB tải về, ~820 MB trên đĩa). Tải Cohere 100K bằng script, rồi giải nén `lab21-paysim.zip` (giảng viên phát qua LMS) ở thư mục gốc repo:

```bash
python3 download_data.py
unzip lab21-paysim.zip
```

2. **Môi trường.** Bật hai container, tạo venv, cài gói, kiểm máy:

```bash
docker compose up -d                       # d21lab-pg :55433, d21lab-qdrant :56334/:56335
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
python3 check_setup.py
```

3. **Chuẩn bị dữ liệu.** `prepare` phải in agreement@10 = 1.0:

```bash
python lab.py prepare
python lab.py bank-prepare
```

Khi `check_setup.py` in `Sẵn sàng` và hai lệnh trên chạy xong, máy đã sẵn sàng. Trước khi đo, tắt mọi container khác (`docker ps`).

Trên Windows, chạy trong PowerShell, kích hoạt venv bằng `.venv\Scripts\Activate.ps1`, giải nén bằng `Expand-Archive lab21-paysim.zip -DestinationPath .`, và bật UTF-8 để script in được tiếng Việt:

```powershell
$env:PYTHONUTF8 = "1"
py check_setup.py
```

## Lịch buổi học (150 phút)

```mermaid
flowchart LR
    P["Trước buổi<br/>cài đặt · CP0"] --> O["0:00 Mở đầu<br/>đề bài · nền"]
    O --> C1["0:20 CP1<br/>ngân sách SLO"]
    C1 --> C2["0:40 CP2<br/>index · đánh đổi"]
    C2 --> C3["1:10 CP3<br/>lọc · RLS"]
    C3 --> C4["1:40 CP4<br/>đua giờ cao điểm"]
    C4 --> C5["2:10 CP5<br/>memo · ở nhà"]
```

| Giờ | Phần | Bạn làm ra |
|---|---|---|
| Trước buổi | Dữ liệu, Docker, venv, `check_setup.py`, `prepare`, `bank-prepare` | `data/bank/tx-branch.parquet`, số kiểm độ trung thực |
| 0:00–0:20 | Mở đầu: đề bài của technical lead, đọc [GUIDE](docs/GUIDE.md) mục 2 | Câu hỏi của bạn về ràng buộc |
| 0:20–0:40 | **CP1** · Phần A: ngân sách độ trễ, exact search, đầu gối | `results/fraud.csv`, `results/ramp.csv` |
| 0:40–1:10 | **CP2** · Phần B: recall–QPS, dao động, recall so với tỉ lệ bắt gian lận | `results/sweep.csv`, `results/pareto.png`, dòng B3 trong `fraud.csv` |
| 1:10–1:40 | **CP3** · Phần C: lọc theo chi nhánh, RLS, 8 phép thử rò rỉ | `results/branch.csv`, `results/leak-*.json` |
| 1:40–2:10 | **CP4** · Phần D: dượt bằng `churn`, tối đa 3 lượt `race` | `results/leaderboard.csv`, `results/race-*.json`, `submission/race-config.json` |
| 2:10–2:30 + ở nhà | **CP5** · Phần E: memo cho hội đồng rủi ro, hoàn thiện báo cáo | `submission/REPORT.md` |

## Lab · Tra vector trong luồng phê duyệt thẻ (150 phút)

| Mốc | Việc | Lệnh |
|---|---|---|
| CP0 · trước buổi | Kiểm máy, chuẩn bị Cohere và PaySim | `python3 check_setup.py` · `python lab.py prepare` · `python lab.py bank-prepare` |
| CP1 · 20′ | Exact search trên PaySim, build HNSW, tăng tải tìm đầu gối | `python lab.py fraud --index none` · `python lab.py build --engine pg-hnsw` · `python lab.py ramp --engine pg-hnsw --set ef_search=40` |
| CP2 · 30′ | Sweep ≥ 3 cấu hình (có Postgres không phải HNSW float32 và Qdrant có nén), vẽ Pareto, đo recall so với catch | `python lab.py sweep --engine <engine>` · `python lab.py plot` · `python lab.py fraud --index hnsw` · `python lab.py fraud --index ivfflat --opt lists=265` |
| CP3 · 30′ | So các chế độ lọc theo chi nhánh, chạy 8 phép thử rò rỉ | `python lab.py branch` · `python lab.py leak` |
| CP4 · 30′ | Dượt không giới hạn, đua tối đa 3 lượt, điền cấu hình cho giảng viên chạy lại | `python lab.py churn …` · `python lab.py race --team hv2101234 …` · `python lab.py leaderboard` |
| CP5 · 20′ + ở nhà | Viết memo Phần E, tự kiểm bài nộp | `python3 -m labkit` |

Khi bị chậm, đừng bỏ CP4: lượt `race` chỉ cần một index đã build (ví dụ `pg-hnsw` từ CP1) và Phần D chiếm 30 điểm. Phần B có thể thu về đúng 3 cấu hình tối thiểu. Tận dụng lúc máy chạy `sweep`, `branch` hay `race` để ghi số của lệnh trước vào `REPORT.md`. Câu hỏi từng phần và lệnh đầy đủ ở [LAB](docs/LAB.md); kiến thức nền ở [GUIDE](docs/GUIDE.md).

## Luật chơi

Xem thêm [quy định khi làm bài](RULES.md).

> [!IMPORTANT]
> - **Tối đa 3 lượt `race`** với mã của bạn; mỗi lượt được ghi vào `results/race-attempts.csv` trước khi chạy, kể cả lượt lỗi. `churn` là tập dượt, không giới hạn.
> - **Điểm đua là QPS chỉ khi đạt cả 6 điều kiện**: recall@10 ≥ 0,90, p99 ≤ 25 ms, insert lag p99 ≤ 2 s, 0 ghost, 0 lỗi, ghi kịp ≥ 95%. Trượt một điều kiện thì điểm đua bằng 0.
> - **Thứ hạng lấy từ lượt giảng viên chạy lại** `submission/race-config.json` trên cùng một máy, nên đừng chọn cấu hình sát ngưỡng.
> - Một mã duy nhất theo MSSV (ví dụ `hv2101234`) cho `--team`, trùng với `team` trong `race-config.json`.
> - Giữ nguyên các tệp trong `FROZEN.sha256` (`lab.py`, `vlab/`, `compose*.yaml`, `labkit/`, …). Mọi tệp trong `results/` phải do `lab.py` sinh, không sửa tay.
> - Không đưa `data/`, file zip dữ liệu, `.venv/` hay `.env` vào commit. Tắt container khác trước khi đo.

## Chấm điểm

Điểm D lấy từ các tệp do `lab.py` sinh và từ lượt giảng viên chạy lại `submission/race-config.json`; điểm J từ `submission/REPORT.md`. Bảng dưới lấy từ [rubric chính thức](RUBRIC.md).

<!-- rubric:start -->
| ID | Hạng mục | Điểm | Loại | Bằng chứng |
|---|---|---:|---|---|
| R1 | Phần A. A1 ngân sách 100 ms chia theo bước và lý do đặt SLO trên p99 (5). A2 p50/p99 của exact search và ngưỡng quy mô cần ANN (4). A3 đầu gối, kiểm Little và số replica cho 2 000 TPS (6). | 15 | J | `results/fraud.csv`, `results/ramp.csv`, REPORT mục A |
| R2 | Phần B. B1 bảng ≥ 3 cấu hình (tính cả `pg-hnsw`), có ít nhất 1 Postgres không phải HNSW float32 và 1 Qdrant có nén, kèm `pareto.png` (8). B2 dao động qua 3 lần chạy và ngưỡng khác biệt đáng tin (3). B3a–B3d: fill < 1, recall khác catch, exact so với ANN, độ trôi (9). | 20 | D + J | `results/sweep.csv`, `results/pareto.png`, `results/fraud.csv`, REPORT mục B |
| R3 | Phần C. C1 fill kỳ vọng so với số đo và vì sao kiểm thử "0 dòng lạ" chưa đủ (6). C2 đường planner chọn và luật chọn đường, C3 strict so với relaxed (6). C4 kết quả 8 phép thử, cách sửa và kiểm thử CI cho 4 đường lách (5). C5 cơ chế bắt buộc filter cho Qdrant (3). | 20 | D + J | `results/branch.csv`, `results/leak-*.json`, REPORT mục C |
| R4 | Phần D. Đạt cả 6 điều kiện SLO trên lượt chạy lại của giảng viên (12). Thứ hạng QPS trong lớp, 0–10 tuyến tính theo hạng (10). 5 câu giải thích dẫn số đo Phần A–C (5). Báo cáo insert lag, erasure lag và write ratio của lượt tốt nhất (3). | 30 | D + J | `submission/race-config.json`, `results/leaderboard.csv`, `results/race-*.json`, REPORT mục D |
| R5 | Phần E, memo ≤ 1 trang. Số đo (3). Cô lập chi nhánh và rủi ro còn lại (4). Dữ liệu nhạy cảm, quyền xoá theo Luật 91/2025 và NĐ 356/2025, cơ chế xoá (4). Vận hành theo TT 09/2020, rollback và giới hạn bằng chứng (4). | 15 | J | REPORT mục E |
<!-- rubric:end -->

`final = min(100, R1 + R2 + R3 + R4 + R5)`, sàn 0. Các [điều kiện áp trần](RULES.md#điều-kiện-áp-trần) trong RULES làm tổng tối đa 40.

Chi tiết: **[`RUBRIC.md`](RUBRIC.md)**.

## Nộp bài

Bài cá nhân. Tạo repo **private** tên `K5-L3L4-Track2-DAY21-HoVaTen-MSSV-VectorFeatureMemory`, đẩy lên nhánh `main`, mời giảng viên, rồi nộp link repo và SHA 40 ký tự của commit cuối trên LMS. Trước khi đẩy:

```bash
python lab.py plot
python lab.py leaderboard
python3 -m labkit                # phải in "Sẵn sàng nộp."
```

Hạn nộp và quy tắc nộp trễ ở [SUBMISSION](SUBMISSION.md).

## Bản đồ repo

```text
README.md            trang này                       RUBRIC.md          cách chấm điểm
AGENTS.md            dành cho agent đang giúp bạn    SUBMISSION.md      cách nộp và tự kiểm
RULES.md             quy định khi làm bài            CHECKPOINTS.md     đầu ra và lệnh từng mốc
check_setup.py       kiểm tra môi trường             download_data.py   tải Cohere 100K
lab.py               mọi lệnh của lab (frozen)       FROZEN.sha256      checksum tệp frozen
vlab/                engine, bench, dữ liệu ngân hàng, RLS (frozen)
compose.yaml         PostgreSQL 18 + pgvector + VectorChord, Qdrant; compose.small.yaml cho máy 4–7 lõi
data/                dữ liệu tải về và giải nén (không commit, trừ SHA256SUMS và README)
docs/                GUIDE, SETUP, LAB, LEGAL_NOTES, TROUBLESHOOTING
labkit/              python3 -m labkit: kiểm hình thức trước khi nộp
results/             bằng chứng do lab.py sinh
submission/          REPORT.md và race-config.json
```

<details>
<summary><b>Lỗi thường gặp</b></summary>

| Triệu chứng | Nguyên nhân | Cách gỡ |
|---|---|---|
| `python3: command not found` | Windows dùng `py` | chạy `py check_setup.py` |
| Chữ Việt in ra lỗi trên Windows | console không dùng UTF-8 | `$env:PYTHONUTF8 = "1"` |
| `Docker chưa chạy` / `Container … chưa chạy` | Docker hoặc container chưa bật | mở Docker Desktop, rồi `docker compose up -d` |
| `Máy có N lõi; cần ít nhất 4` hoặc cảnh báo dưới 8 lõi | `compose.yaml` ghim lõi 0–7 | `docker compose -f compose.yaml -f compose.small.yaml up -d` |
| `Thiếu dữ liệu …` hoặc `… sai checksum` | chưa tải, tải dở hoặc chưa giải nén zip | `python3 download_data.py`, giải nén lại `lab21-paysim.zip` ở thư mục gốc repo |
| `Index hiện tại của … là …` | `build` thay index cũ cùng họ engine | chạy lệnh `build` mà thông báo gợi ý |
| `Index … còn dữ liệu của một lượt churn/race bị dừng giữa chừng` | Ctrl+C hoặc lỗi giữa lượt tải | build lại bằng lệnh trong thông báo |
| catch = 1,0 trong `fraud.csv` | dấu hiệu rò nhãn, không phải kết quả tốt | đọc [GUIDE](docs/GUIDE.md) mục 3.1 |
| QPS thấp bất thường | container khác chiếm CPU | `docker ps`, tắt container không thuộc lab |

Bảng đầy đủ và 9 bẫy đã gặp khi soạn lab: [TROUBLESHOOTING](docs/TROUBLESHOOTING.md).

</details>

## Liên kết với các ngày khác

| Hướng | Ngày | Liên kết với Day 21 |
|---|---|---|
| Nhận | Day 19 | Bronze, Silver, Gold: bảng giao dịch đã làm sạch là nguồn cho memory vector; feature chỉ lấy từ thông tin có trước giao dịch. |
| Nhận | Day 20 | Q06 và cutoff Gold về độ tươi trở thành `insert_lag_p99_s` ≤ 2 s. Phân loại dữ liệu cá nhân, lọc theo vùng và PDP có audit trở thành cô lập chi nhánh bằng RLS và quyền xoá theo khách hàng. |

## Ghi công

Vector search dùng [pgvector](https://github.com/pgvector/pgvector) 0.8.2 và [VectorChord](https://github.com/tensorchord/VectorChord) 1.1.1 trên PostgreSQL 18, và [Qdrant](https://qdrant.tech/) 1.20.3. Tập Cohere 100K lấy từ bộ dữ liệu công khai của [VectorDBBench](https://github.com/zilliztech/VectorDBBench). Dữ liệu giao dịch mô phỏng [PaySim](https://www.kaggle.com/datasets/ealaxi/paysim1) (E. A. Lopez-Rojas, A. Elmir, S. Axelsson, 2016), giấy phép CC-BY-SA-4.0, bản mirror Hugging Face `kohdified/synthetic-financial-data`. Quyền xoá và phân loại dữ liệu cá nhân theo Luật Bảo vệ dữ liệu cá nhân 91/2025/QH15 và Nghị định 356/2025/NĐ-CP; an toàn hệ thống thông tin ngân hàng theo Thông tư 09/2020/TT-NHNN. Diễn giải ngắn, không chép nguyên văn; đây không phải tư vấn pháp lý. VinUniversity · AI20K · Track 2.

## Góp ý bài lab (30 giây)

Chia sẻ phần hướng dẫn còn khó hiểu qua [form góp ý K5](https://docs.google.com/forms/d/e/1FAIpQLSd8Mh7YkGEn-hnaePgbli4KqJ8-rkzCrFOIjr3YyCcrDs1UHA/viewform?usp=publish-editor), chọn **Track 2**, rồi **L3L4 · Day21**. Form không yêu cầu email, họ tên hoặc MSSV.
