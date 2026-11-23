# NYC 311 Service Request Analytics

## 1. Giới thiệu

Project phân tích đặc điểm và xu hướng yêu cầu dịch vụ công tại New York trong giai đoạn **2022–2025** dựa trên dữ liệu **NYC 311 Service Requests**.

Mục tiêu chính:

- phân tích xu hướng số lượng yêu cầu theo thời gian;
- xác định các loại complaint phổ biến;
- phân tích thời điểm phát sinh yêu cầu theo tháng, ngày trong tuần và giờ;
- phân tích phân bố theo Borough và Community Board;
- phân tích thời gian đóng yêu cầu;
- phân tích cơ quan tiếp nhận yêu cầu;
- phân tích các kênh gửi yêu cầu;
- xây dựng dashboard Streamlit có bộ lọc tương tác và cơ chế cập nhật dữ liệu định kỳ.

> **Kho phân tích toàn thành phố** giữ nguyên `created_date` từ `2022-01-01` đến trước `2026-01-01` (13.506.494 dòng). `dashboard/refresh_data.py` chỉ bảo trì kho lịch sử này; không chạy trong workflow Compare.
>
> **Compare hỗ trợ lựa chọn cả 5 borough: Manhattan, Brooklyn, Queens, Bronx, Staten Island.** Bộ lọc borough → ZIP → địa chỉ và truy vấn PostgreSQL không còn cố định Queens. Dữ liệu địa chỉ chỉ được mở cho những khu vực đã backfill hoàn tất. Phạm vi thực tế đã được xác nhận bằng dữ liệu trong bản nộp là **Queens + ZIP nguồn 11377**: **24.068 dòng nguồn → 24.064 yêu cầu hợp lệ, 2.768 khóa địa điểm**, `verification.passed = true`. Chưa có `DATABASE_URL` trong phiên này để kiểm tra thêm phạm vi trên PostgreSQL hiện tại. Không gọi toàn NYC đã thu thập đầy đủ và không trộn 1.590 dòng thử nghiệm. Xem mục 15.

---

## 2. Nguồn dữ liệu

Nguồn chính:

- **NYC Open Data**
- Dataset: **311 Service Requests from 2020 to Present**
- Dataset ID: `erm2-nwe9`

Snapshot ban đầu của project gồm:

| Năm | Số request |
|---:|---:|
| 2022 | 3,169,960 |
| 2023 | 3,224,723 |
| 2024 | 3,456,770 |
| 2025 | 3,655,041 |
| **Tổng** | **13,506,494** |

Dữ liệu được lưu theo tháng dưới dạng **Parquet + Snappy** để giảm dung lượng và tăng tốc độ đọc.

---

## 3. Cấu trúc project

```text
nyc311_analysis/
│
├── .streamlit/
│   └── config.toml
│
├── dashboard/
│   ├── app.py
│   ├── build_dashboard_cache.py
│   ├── refresh_data.py
│   └── run_refresh.ps1
│
├── data/
│   ├── external/
│   │   └── nyc_community_districts.geojson
│   ├── metadata/
│   │   └── refresh_state.json
│   ├── processed/
│   │   └── *_processed.parquet
│   └── raw/
│       └── *_raw.parquet
│
├── logs/
│   └── refresh_*.log
│
├── notebooks/
│   ├── 01_data_collection.ipynb
│   ├── 02_data_cleaning.ipynb
│   └── 03_eda_visualization.ipynb
│
├── outputs/
│   ├── charts/
│   └── tables/
│
├── src/
│
├── .gitignore
├── README.md
└── requirements.txt
```

---

## 4. Môi trường

### Python

Khuyến nghị dùng Python 3.11+.

### Tạo môi trường ảo

Windows PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

### Cài thư viện

```powershell
pip install -r requirements.txt
```

`requirements.txt`:

```text
pandas==3.0.6
numpy==2.5.3
requests==2.34.2
matplotlib==3.11.2
seaborn==0.13.2
plotly==7.1.0
streamlit==1.65.0
pyarrow==25.0.1
jupyter==1.1.1
duckdb>=1.4,<3
psycopg[binary]>=3.2,<4
tzdata>=2025.1
```

> Không cần đóng gói thư mục `.venv/` khi nộp project. Người dùng khác chỉ cần tạo môi trường mới và chạy `pip install -r requirements.txt`.

---

## 5. Quy trình xử lý dữ liệu

### Bước 1 — Thu thập dữ liệu

Notebook:

```text
notebooks/01_data_collection.ipynb
```

Notebook thực hiện:

- kết nối NYC Open Data;
- kiểm tra metadata và kết nối API;
- đếm số request theo tháng;
- tải dữ liệu 2022–2025 theo 48 monthly partitions;
- kiểm tra `row_count`, `unique_key`, phạm vi ngày và schema;
- lưu dữ liệu raw dạng Parquet;
- tải Community District GeoJSON phục vụ bản đồ.

Trong notebook, biến:

```python
RUN_FULL_DOWNLOAD = False
```

được giữ `False` trong bản nộp để tránh tải lại toàn bộ ~13.5 triệu dòng khi vô tình Run All.

---

### Bước 2 — Làm sạch và tạo biến mới

Notebook:

```text
notebooks/02_data_cleaning.ipynb
```

Các bước chính:

- chuẩn hóa missing/placeholder;
- chuẩn hóa kiểu dữ liệu;
- chuẩn hóa borough, status và channel;
- parse `created_date`, `closed_date`;
- kiểm tra duplicate;
- tạo các biến:
  - `year`
  - `month`
  - `weekday`
  - `hour`
  - `is_weekend`
  - `closure_valid`
  - `closure_hours`
  - `has_coordinates`

Quy tắc `closure_valid`:

```text
closed_date tồn tại
AND closed_date >= created_date
AND closed_date <= source snapshot
```

`closure_hours` chỉ được tính với các record có closure hợp lệ.

---

### Bước 3 — EDA và trực quan hóa

Notebook:

```text
notebooks/03_eda_visualization.ipynb
```

Các nhóm phân tích:

- tổng quan số lượng request;
- complaint type;
- xu hướng theo năm/tháng;
- seasonality;
- weekday × hour;
- borough và Community Board;
- chuẩn hóa borough theo dân số Census 2020;
- closure-time distribution;
- agency;
- request channel.

Các bảng tổng hợp phục vụ dashboard được lưu trong:

```text
outputs/tables/
```

---

## 6. Chạy dashboard

Từ thư mục root project:

```powershell
.\.venv\Scripts\python.exe -m streamlit run dashboard/app.py
```

Dashboard có hai chế độ, với bộ lọc riêng:

- **So sánh địa chỉ:** chọn borough trong cả năm borough, chọn ZIP phụ thuộc borough, rồi tìm tối đa ba địa chỉ. Đổi borough sẽ đặt lại ZIP/địa chỉ; đổi ZIP đặt lại địa chỉ. Borough chưa có dữ liệu sẽ báo chưa thu thập/công bố và khóa lựa chọn địa chỉ, không hiển thị 0 phản ánh. Mặc định xem **toàn bộ lịch sử đã thu thập**, có thể đổi sang 365 ngày hoặc 24 tháng. Ngay sau bảng tóm tắt là câu hỏi kiểm tra từng địa chỉ, tiếp đến **cột ngang nhóm** và diễn biến ngày/tháng/quý. Không vẽ biểu đồ khi bộ lọc không có kết quả. **Yêu cầu gốc để đối chiếu** chỉ xem trước 10 dòng với nhãn dễ hiểu; CSV chứa đầy đủ các yêu cầu đang xem. Metadata ở **Nguồn dữ liệu và phương pháp**. Ví dụ khám phá không phải căn hộ đã xác minh hoặc bảng xếp hạng.
- **Khám phá lịch sử NYC 311:** **Tổng quan – Theo thời gian – Theo khu vực**, dùng các bảng tổng hợp Parquet đủ 48 tháng 2022–2025. Bộ lọc năm, khu vực và nhóm phản ánh chỉ áp dụng ở đây. Mỗi trang có kết quả chính tính từ bộ lọc hiện tại. Mã và kết quả phân tích cơ quan, kênh gửi, giờ/thứ, thời gian đóng vẫn được giữ để tham khảo, không chiếm màn hình chính.

| Trang / biểu đồ | Câu hỏi trả lời |
|---|---|
| Tổng quan: bốn KPI, một cột theo năm và kết luận nhanh | Tổng thay đổi ra sao, loại phản ánh nào cần xem sâu hơn? |
| Theo thời gian: tổng theo tháng, các đường năm T1–T12, ba ý diễn giải | Mốc nào nổi bật và mức tăng có lặp lại ở cùng những tháng không? Hai biểu đồ dùng cùng bộ lọc. |
| Theo khu vực: chuyển số lượng / yêu cầu trên 1.000 dân, chọn Borough / địa bàn cộng đồng | Q2: thứ hạng thay đổi thế nào sau khi chuẩn hóa dân số? |
| Compare: cột ngang nhóm, diễn biến ngày/tháng/quý, câu hỏi từng địa chỉ | Vấn đề gì từng được ghi nhận, có xuất hiện gần đây không và cần kiểm tra gì trước khi thuê? |

Số ngày/tháng là số ngày/tháng lịch khác nhau của `created_date` theo New York. Quy tắc “lặp lại theo ngày” cần ít nhất hai ngày khác nhau; nhiều yêu cầu cùng ngày không chứng minh nhiều sự cố. Số yêu cầu không phải số người, số sự cố độc lập hay điểm chất lượng nhà. Khi 365 ngày không có kết quả, trang ghi **“Không ghi nhận phản ánh phù hợp trong 365 ngày gần nhất. Phản ánh gần nhất được ghi nhận vào [ngày thực tế].”** nếu có lịch sử phù hợp trước đó. Ngày này thuộc đúng địa chỉ và nhóm vấn đề đã chọn; nếu chưa có thì nói rõ chưa ghi nhận trong lịch sử. Cửa sổ 365 ngày tính lùi từ mốc dữ liệu công bố, không từ ngày máy tính. Thiếu phạm vi kiểm chứng thì không điền 0.

Thiết kế tái sử dụng hero, navy–teal, gradient nhẹ, biểu tượng và kiểu thẻ từ lịch sử Git `70e6c4b`, theo hai ảnh tham chiếu; các khối kết luận có số liệu theo bộ lọc và bước xem tiếp. Giữ một biểu đồ ở Tổng quan, hai biểu đồ cùng phạm vi ở Theo thời gian; bỏ biểu đồ đóng góp khỏi màn hình chính nhưng giữ helper/mã nghiên cứu. Đóng góp được nêu ngắn trong kết luận, bằng số năm cuối trừ năm đầu, không chia cho tổng thay đổi.

Bốn KPI Tổng quan là tổng yêu cầu, số loại phản ánh, trung vị thời gian đóng hợp lệ và tỷ lệ hồ sơ đóng hợp lệ. Đọc bảng tổng hợp đóng hồ sơ chính xác đã có, không quét lại 13,5 triệu dòng. Hợp lệ là có ngày đóng, không trước ngày tạo và không sau mốc snapshot của bảng tổng hợp. Tỷ lệ = số hợp lệ / tổng yêu cầu trong cùng bộ lọc; không phải tỷ lệ sửa chữa thực tế. Trung vị chỉ có khi chọn một năm hoặc đủ bốn năm mà có cache chính xác; chọn hai/ba năm để trống, không lấy trung bình các trung vị năm.

Ví dụ kết quả từ bảng tổng hợp thật, toàn thành phố 2022–2025: tổng tăng **485.081 yêu cầu (+15,3%)**; đỗ xe sai quy định chiếm **14,6%** trong toàn giai đoạn và tăng **171.314**, thu gom đồ cồng kềnh giảm **47.008**. Những kết quả này không được áp dụng trực tiếp để kết luận một địa chỉ.

Tỷ lệ theo dân số là **yêu cầu cộng dồn trong các năm chọn ÷ Census 2020 × 1.000**, không phải bình quân năm hoặc tỷ lệ dân bị ảnh hưởng. Khu vực thiếu mẫu số vẫn được giữ ở số lượng và để trống tỷ lệ.

---

## 7. Cơ chế cập nhật dữ liệu định kỳ

### 7.1. Mục đích

Population nghiên cứu luôn cố định là các request được tạo trong **2022–2025**. Mục này mô tả công cụ bảo trì kho lịch sử cũ, **không nằm trong lịch Actions Compare** và chưa chạy lại trong lượt hoàn thiện. Việc cập nhật Compare không làm biểu đồ toàn thành phố có dữ liệu 2026.

Tuy nhiên, request lịch sử vẫn có thể được NYC cập nhật về:

- `status`;
- `closed_date`;
- thông tin xử lý;
- thời điểm cập nhật xử lý.

Vì vậy project có cơ chế đọc lại nguồn và cập nhật định kỳ thay vì giữ snapshot hoàn toàn tĩnh.

### 7.2. Script cập nhật

```text
dashboard/refresh_data.py
```

Luồng xử lý:

```text
NYC Open Data
      ↓
kiểm tra các record 2022–2025 được cập nhật sau lần đồng bộ trước
      ↓
fetch incremental rows
      ↓
upsert theo unique_key
      ↓
rebuild raw partition bị ảnh hưởng
      ↓
rebuild processed partition bị ảnh hưởng
      ↓
rebuild dashboard cache
      ↓
update refresh_state.json
```

Incremental query sử dụng `resolution_action_updated_date` và có lookback ngắn để giảm nguy cơ bỏ sót các cập nhật được công bố trễ.

### 7.3. Khởi tạo metadata refresh

```powershell
python dashboard/refresh_data.py --bootstrap
```

### 7.4. Kiểm tra nguồn nhưng chưa sửa dữ liệu

```powershell
python dashboard/refresh_data.py --check-only
```

Kiểm tra chính xác từ watermark, không dùng lookback:

```powershell
python dashboard/refresh_data.py --check-only --no-lookback
```

### 7.5. Refresh thật

```powershell
python dashboard/refresh_data.py
```

Nếu có thay đổi, script sẽ:

- tải các record thay đổi;
- cập nhật monthly raw Parquet;
- xử lý lại các monthly processed partitions liên quan;
- build lại dashboard cache;
- cập nhật `data/metadata/refresh_state.json`.

---

## 8. Build lại dashboard cache thủ công

Nếu cần rebuild cache mà không gọi API:

```powershell
python dashboard/build_dashboard_cache.py
```

Các cache chính:

```text
dashboard_request_cube.parquet
dashboard_time_cube.parquet
dashboard_board_cube.parquet
dashboard_agency_cube.parquet
closure_overall_summary_final.parquet
dashboard_cache_metadata.json
```

---

## 9. GitHub Actions cho Compare sau backfill

`.github/workflows/rental-sync.yml` chạy hằng ngày lúc **08:23 UTC / 15:23 Việt Nam**, có `workflow_dispatch`. Lịch chỉ có hiệu lực khi workflow ở nhánh mặc định của repository. Mã hiện được sửa trên `feature/rental-comparison`; chưa commit/push hay triển khai lịch trong phiên này.

Kiểm tra GitHub API ngày **18/11/2026** trả về **`total_count = 0`** cho các workflow run của repository. Vì vậy hiện mới có mã workflow, **chưa kiểm chứng job hoặc cron chạy thành công thật**. Xem [GitHub Actions của dự án](https://github.com/phinn-19/NYC311-Analytics/actions).

Workflow chỉ chạy `--sync`: **không tự khởi tạo backfill**. Nó kiểm tra PostgreSQL có backfill thành công cho đúng phiên bản phạm vi trước khi gọi NYC API, rồi đối chiếu toàn bộ phạm vi địa lý nhỏ đã công bố để nhận cả yêu cầu mới và thay đổi của yêu cầu cũ. Phạm vi thực tế được đọc từ PostgreSQL, không dựa vào file checkpoint của runner. Nếu thiếu backfill, secret, API lỗi hoặc vượt dung lượng, job thất bại và không nâng mốc bao phủ.

Không dùng Windows Task Scheduler cho cập nhật cloud. Wrapper `dashboard/run_refresh.ps1` được giữ để bảo toàn công cụ lịch sử cũ.

Compare dùng Streamlit fragment kiểm tra phiên công bố trên PostgreSQL mỗi **60 giây** khi trang đang mở. Mốc này là khóa của bộ nhớ đệm truy vấn chi tiết, nên sau đồng bộ thành công trang có thể đọc dữ liệu mới mà không tải file thủ công. Kiểm thử AppTest đã mô phỏng thay đổi phiên công bố và xác nhận số liệu đổi; vẫn cần kiểm thử đầu cuối bằng một workflow thật và trang đang mở.

---

## 10. Phạm vi và lần cập nhật trên dashboard

Compare đọc metadata và lần đồng bộ thành công gần nhất từ PostgreSQL; chi tiết ở **Nguồn dữ liệu và phương pháp**. Nhận mọi phạm vi địa lý `geo-v2` hợp lệ thuộc năm borough, có borough + ZIP rõ ràng, backfill hoàn tất và audit hợp lệ. Truy vấn detail qua membership và đối chiếu đúng phạm vi ngày, borough, ZIP, loại phản ánh của chính scope đó; dữ liệu thử nghiệm/BBL pilot không được ghép vào. Bộ nhớ đệm có khóa borough, ZIP và phiên công bố, tự đọc thêm phạm vi mới sau khi backfill. Khi PostgreSQL lỗi, trang báo chưa đọc được dữ liệu, không suy ra số 0 hoặc nhà an toàn.

Chế độ lịch sử luôn ghi **2022–2025** và tổng theo bộ lọc, độc lập với lần cập nhật Compare. `data/metadata/refresh_state.json` tiếp tục được công cụ bảo trì kho lịch sử sử dụng; nó không phải checkpoint của GitHub Actions.

---

## 11. Một số lưu ý khi diễn giải

### Request count

Số request không tương đương số người dân duy nhất.

### Service demand

Dữ liệu phản ánh **recorded 311 service requests**, không phải toàn bộ nhu cầu dịch vụ công thực tế.

### Closure time

```text
closure_hours = closed_date - created_date
```

được diễn giải là **recorded closure time**, không phải thời gian xử lý vật lý thực tế của agency.

Phân phối closure time lệch phải mạnh, vì vậy ưu tiên median và percentile hơn mean.

### Agency

Số request theo agency phản ánh workload/service portfolio, không dùng trực tiếp để xếp hạng hiệu suất vì mỗi agency xử lý các loại yêu cầu khác nhau.

### Population normalization

Chỉ số request theo dân số sử dụng population Census 2020 làm denominator tham chiếu, không có nghĩa một người dân gửi đúng số request tương ứng.

---

## 12. Đóng gói project

Không đưa các thư mục/file sau vào ZIP nộp bài:

```text
.venv/
.git/
__pycache__/
.ipynb_checkpoints/
*.pyc
.streamlit/secrets.toml
.env
```

Nên giữ:

```text
dashboard/
data/
notebooks/
outputs/
logs/
src/
.streamlit/
requirements.txt
README.md
.gitignore
```

---

## 13. Cách chạy nhanh project

```powershell
# 1. Activate environment
.\.venv\Scripts\Activate.ps1

# 2. Install dependencies nếu cần
pip install -r requirements.txt

# 3. Chạy dashboard
streamlit run dashboard/app.py
```

Refresh dữ liệu thủ công:

```powershell
python dashboard/refresh_data.py
```

Build cache thủ công:

```powershell
python dashboard/build_dashboard_cache.py
```

---

## 14. Công nghệ sử dụng

- Python
- Pandas
- NumPy
- Requests
- PyArrow / Parquet
- Matplotlib
- Seaborn
- Plotly
- Streamlit
- NYC Open Data / Socrata API
- PostgreSQL Supabase (database trực tuyến duy nhất)
- DuckDB cho phân tích Parquet cục bộ
- GitHub Actions cho cập nhật Compare

## 15. Backfill địa lý Compare và nghiệm thu

### Phạm vi được chọn sau khi đếm nguồn

Phạm vi mặc định: **mọi yêu cầu có `borough = 'QUEENS'` và `incident_zip = '11377'`**, thuộc bốn loại `HEAT/HOT WATER`, `Noise - Residential`, `UNSANITARY CONDITION`, `PLUMBING`, với `created_date >= 2022-01-01` và `< mốc bắt đầu lần chạy` theo giờ New York. Không lọc ba BBL cũ và không lấy một mẫu nhỏ đại diện cả ZIP.

Truy vấn API thực tế ngày **18/11/2026 theo giờ Việt Nam**, mốc nguồn kiểm tra `2026-11-17T12:19:01` theo New York:

| Loại phản ánh | Số yêu cầu nguồn |
|---|---:|
| HEAT/HOT WATER | 8.085 |
| Noise - Residential | 11.896 |
| UNSANITARY CONDITION | 2.802 |
| PLUMBING | 1.285 |
| **Tổng phải thu thập đầy đủ** | **24.068** |

Kế hoạch đếm được **2.760 chuỗi `incident_address` khác nhau**; số này khác số khóa địa điểm vì khóa còn chứa borough, ZIP và BBL hợp lệ nếu có. Chương trình đếm lại ở mỗi lần chạy, không cố định số 24.068.

Backfill thật có run `f3aa69e5-3ec8-4b98-9e86-cb9d5cbd1112`, scope `geo-v2-c90b582a6f3dcbd8`. Manifest đóng băng phạm vi từ `2022-01-01 00:00:00` đến trước **`2026-11-17 12:57:17` (New York)**. Ngày tạo quan sát thực tế: **`2022-01-01 00:03:16` – `2026-11-16 00:35:25`**.

| Kết quả backfill | Số thực tế |
|---|---:|
| Bảng chi tiết trước backfill, gồm dữ liệu thử nghiệm (manifest) | 1.590 |
| Dòng nguồn dự kiến / raw đã tải | 24.068 / 24.068 |
| Yêu cầu hợp lệ thuộc phạm vi Compare | 24.064 |
| Dòng bị loại khỏi Compare | 4 |
| Khóa địa điểm có thể chọn | 2.768 |
| BBL gắn nhiều khóa địa chỉ | 111 |
| Thiếu BBL ở nguồn | 576 |
| Thiếu chuỗi địa chỉ ở nguồn | 0 |
| Raw Parquet của run | 954.376 byte |

Bốn dòng bị loại chỉ ghi tên đường, không có số nhà: `52939986` BULOVA AVENUE, `66443638` WOODSIDE AVENUE, `68744487` LAUREL HILL BOULEVARD, `69731541` MAURICE AVENUE. Không tự tạo số nhà. 2.768 là **khóa địa điểm**, không phải số tòa nhà đã xác minh; 111 BBL nhiều địa chỉ không được tự động gộp.

Người vận hành xác nhận PostgreSQL đã công bố các số trên và `verification.passed = true`. Lượt hoàn thiện giao diện đã đọc raw thật, chạy lại cùng bộ làm sạch và đối chiếu đúng 24.068 → 24.064 → 2.768, 111 BBL; checksum raw khớp manifest. Manifest ghi tải xong lúc **17/11/2026 17:59:53 UTC** (18/11 00:59:53 Việt Nam); đây là **mốc tải raw**, không thay thế `last_success_at` của PostgreSQL. Phiên này chưa có kết nối để đọc lại dung lượng database, tổng vật lý sau upsert gồm legacy, hay lần đồng bộ thành công mới nhất. Dùng `--report` để lấy các giá trị hiện tại; không cộng cơ học 1.590 + 24.064 vì khóa có thể chồng lấn.

Đã khảo sát thêm 11 ZIP để so sánh dung lượng; ví dụ Queens 11104 có 14.126 dòng, Brooklyn 11226 có 100.005 dòng. Chọn toàn ZIP 11377 để có nhiều địa chỉ trong một khu vực công khai, vẫn đủ nhỏ cho kiểm soát dung lượng. Nếu database thực tế không còn đủ chỗ, chương trình **dừng toàn bộ**, không tự thu hẹp ZIP, không cắt dòng hoặc đánh dấu hoàn tất một phần.

### Lưu trữ, chất lượng và công bố

Luồng: **NYC API → raw Parquet → kiểm tra/làm sạch → PostgreSQL Supabase → Streamlit**. Giữ nguyên 48 raw và 48 processed Parquet lịch sử (mỗi bộ 13.506.494 dòng); các biểu đồ toàn thành phố vẫn đọc bảng tổng hợp Parquet 2022–2025. Không có database trực tuyến khác. Dashboard không gọi NYC API.

- `src/rental_collect.py` xác minh schema hiện hành đủ 13 trường, trong đó có `incident_zip`, địa chỉ, BBL và hai trường xử lý. Phân trang theo `created_date, unique_key`, retry/backoff lỗi mạng/429/5xx; đối chiếu số dòng trước/sau, khóa duy nhất và generation nguồn.
- `--backfill` nạp toàn bộ phạm vi. Raw của mọi dòng, kể cả thiếu địa chỉ/BBL, nằm ở `data/rental/runs/<run_id>/raw.parquet`, kèm manifest, checksum SHA-256 và audit. Không sửa snapshot cũ.
- Chỉ các dòng có số nhà + tên đường ghi ở nguồn và borough hợp lệ mới vào Compare. Đây là kiểm tra cú pháp/khả năng gắn địa điểm, không phải xác minh địa chỉ bằng bản đồ. Dòng không dùng được vẫn có trong raw và số loại trừ được báo rõ.
- Thiếu BBL vẫn giữ được địa chỉ hợp lệ: khóa theo borough + ZIP + địa chỉ. Có BBL hợp lệ thì khóa chứa BBL + borough + ZIP + địa chỉ. Chỉ chuẩn hóa chữ hoa/khoảng trắng; không suy ra BBL/địa chỉ từ trường khác. `NY AVENUE`/`NEW YORK AVENUE` được báo thành ứng viên cần xác minh, không tự gộp. BBL có thể chứa nhiều địa chỉ.
- `public.nyc311_rental_demo` là bảng chi tiết cũ được bổ sung cột; upsert `unique_key`, hash nội dung để tránh ghi lại dòng không thay đổi. Raw JSONB gần nhất giúp truy vết trong database, không giữ thêm toàn bộ bản sao mỗi ngày vô hạn.
- `nyc311_rental_sync_runs` và `nyc311_rental_stage` lưu bền vững phạm vi đóng băng, source generation, cursor, trang raw đã nhận, thời gian, số tải/thêm/sửa/không đổi/lỗi. Lease có thời hạn và kiểm tra chủ sở hữu trong giao dịch, tương thích Transaction pooler. Khi runner chết, lần sau có thể tiếp tục nếu generation/số đếm còn khớp; nếu nguồn đổi thì đánh dấu superseded và bắt đầu lại, không trộn hai phiên nguồn.
- `nyc311_rental_membership` và `nyc311_rental_coverage` được công bố **trong cùng giao dịch** với upsert. Lưu ngày bao phủ `[từ, đến)`, số nguồn dự kiến/thực tải, số đưa vào Compare, số địa chỉ, thiếu/không dùng được, mốc backfill hoàn tất và lần đồng bộ thành công. Dòng rời phạm vi hoặc mất địa chỉ dùng được bị bỏ khỏi membership; không xóa dữ liệu chi tiết cũ.
- Dashboard chỉ liệt kê địa chỉ từ phạm vi đã backfill và công bố thành công. Chưa thu thập đủ thì không hiển thị 0 giả; tháng có 0 chỉ được điền trong thời gian/loại đã đối chiếu đầy đủ. ZIP là ZIP ghi trong dữ liệu nguồn; phản ánh thiếu/sai ZIP có thể nằm ngoài phạm vi.

### Dung lượng và cập nhật sau backfill

[Supabase Free công bố 500 MB database](https://supabase.com/pricing). ETL có trần an toàn **400.000.000 byte** và kiểm tra `pg_database_size(current_database())` trước tải, từng trang và trước/sau ghi. Ước tính đỉnh bổ sung gồm chi tiết, raw staging, chỉ mục/TOAST/MVCC; tối thiểu 8.192 byte/dòng hoặc cao hơn theo probe tối đa 100 dòng. Probe không phải tập dữ liệu được công bố.

Kế hoạch nguồn thực tế: **24.068 × 8.192 = 197.165.056 byte**, khoảng 197 MB dung lượng đỉnh bổ sung, **chưa cộng database đang dùng**. Đây là **ước tính trước tải**, không phải dung lượng PostgreSQL đo được sau backfill. Mọi lần chạy vẫn đo và kiểm tra lại. Giới hạn số dòng mặc định/trần mã nguồn **50.000** là điều kiện dừng phụ, không phải giới hạn âm thầm cắt kết quả; kiểm tra dung lượng thường chặn sớm hơn. Bản kế hoạch đếm đã lưu được chạy với ngưỡng 25.000, vẫn chứa đủ 24.068 dòng nguồn. Nếu phạm vi tăng vượt khả năng lưu trữ, cần lập kế hoạch lại công khai.

Sau backfill, Actions đối chiếu lại toàn lịch sử của **phạm vi ZIP này** mỗi ngày. Khoảng chồng lấn là toàn bộ phạm vi nhỏ, bắt cả thay đổi địa chỉ/nội dung trên yêu cầu cũ không đổi `resolution_action_updated_date`. Không quét lại toàn kho 13,51 triệu dòng. Generation/count hai đầu là kiểm tra nhất quán thận trọng, không phải cam kết API có snapshot giao dịch bất biến.

Raw của run gián đoạn tồn tại trong PostgreSQL staging; stage đã hoàn tất/superseded được dọn. Raw Parquet/manifest/audit trên runner được tải lên artifact GitHub, **giữ 14 ngày**. Backfill chạy trên máy giữ raw ở ổ đĩa máy. Muốn lưu mọi phiên raw lâu hơn cần tải artifact xuống; hệ thống không tuyên bố có kho raw vĩnh viễn trên cloud. Metadata và nhật ký nằm bền vững trong PostgreSQL.

### Khởi tạo thêm phạm vi và kiểm tra

**Không cần migration cho thay đổi giao diện này.** Các bảng hiện có đã chứa borough/ZIP và nhiều scope. Không có dependency mới. Khi thêm phạm vi thuộc Manhattan, Brooklyn, Bronx hoặc Staten Island, giao diện tự nhận dữ liệu sau khi scope hợp lệ được công bố; không sửa tên borough trong mã và không tạo database khác.

Ví dụ mở rộng **một ZIP** (Manhattan 10001 chỉ là ví dụ cấu hình, chưa phải phạm vi đã xác nhận có dữ liệu). Trước hết chạy kế hoạch để đếm API và kiểm tra dung lượng PostgreSQL; chỉ backfill khi kế hoạch nằm trong trần an toàn:

```powershell
.\.venv\Scripts\python.exe src/load_rental_clean.py --borough MANHATTAN --zip 10001
.\.venv\Scripts\python.exe src/load_rental_clean.py --backfill --borough MANHATTAN --zip 10001
```

Thay borough bằng `BROOKLYN`, `QUEENS`, `BRONX`, `STATEN ISLAND` và ZIP được chọn khi cần phạm vi khác. Không chạy tải cả năm borough vô điều kiện; mỗi phạm vi phải được đếm/ước tính và có đủ chỗ trong Supabase Free. Chưa thực hiện các lệnh mở rộng này trong phiên sửa giao diện.

Điều kiện: môi trường `.venv` đã cài `requirements.txt`, và biến môi trường `DATABASE_URL` chứa URI SSL Transaction pooler cổng 6543 của **Supabase hiện có**. Không dán mật khẩu vào source hoặc commit file secrets.

Backfill ZIP 11377 đã hoàn tất theo xác nhận người vận hành; **không cần chạy lại chỉ để mở dashboard**. Lệnh tái lập toàn phạm vi khi cần, tự đếm/ước tính/chặn dung lượng trước tải:

```powershell
.\.venv\Scripts\python.exe src/load_rental_clean.py --backfill --borough QUEENS --zip 11377
```

Kiểm tra kết quả thật trên PostgreSQL:

```powershell
.\.venv\Scripts\python.exe src/load_rental_clean.py --report
```

Báo cáo JSON có số dòng database trước backfill trong `latest_runs[].plan.database_rows_before`, số sau trong `total_stored_rows_including_legacy`, số raw dự kiến/thực tải, số đưa vào Compare, số thêm/sửa/không đổi, số địa chỉ, số thiếu/loại, địa lý, thời gian dữ liệu, `backfill_completed_at`, `last_success_at` và `database_bytes`. Chỉ kết luận đã mở rộng khi scope có `status=complete`, backfill đã hoàn tất, raw tải khớp số nguồn, và số PostgreSQL khớp số địa chỉ hợp lệ đã kiểm tra.

GitHub: **Settings → Secrets and variables → Actions**, tạo secret `DATABASE_URL`; `SOCRATA_APP_TOKEN` là tùy chọn. Đưa workflow đã duyệt lên nhánh mặc định để lịch chạy; có thể chạy thủ công qua Actions. Lịch vẫn bị chặn trước backfill thành công. Streamlit Cloud: chọn `dashboard/app.py`, đặt `DATABASE_URL` trong **Advanced settings / Secrets** dạng TOML. Cả ETL/dashboard dùng SSL và `prepare_threshold=None`; không in URI trong lỗi. Bảng Compare bật RLS; nếu dùng role đọc riêng thì cần cấp SELECT/policy phù hợp, không mở dữ liệu cho anonymous.

### Tình trạng nghiệm thu trong phiên sửa mã

**ĐÃ KIỂM THỬ:** 51 ca `unittest` đạt. Gồm phân trang/API lỗi, upsert, địa chỉ nhiều cách viết, BBL nhiều địa chỉ, checkpoint/lease/dung lượng, chặn lịch trước backfill và raw backfill thật. Streamlit AppTest kiểm tra Compare bằng fixture ghi rõ là mô phỏng: chọn cả năm borough, ZIP phụ thuộc borough, đặt lại lựa chọn khi đổi vùng, cùng ZIP ở hai borough không trộn dữ liệu, vùng chưa công bố không hiển thị 0, không nhận legacy/phạm vi thiếu thông tin; chọn 1/2/3 địa chỉ, bộ lọc thời gian/loại, thông báo 365 ngày, biểu đồ ngang, không vẽ biểu đồ rỗng và đọc lại sau phiên công bố mới. Kiểm tra lỗi PostgreSQL và KPI trung vị không bị lấy trung bình sai. Ba trang lịch sử dùng bảng tổng hợp thật trong AppTest và Chrome; bộ lọc, địa bàn cộng đồng, tỷ lệ dân số hoạt động. Lệnh: `.\.venv\Scripts\python.exe -m unittest discover -s tests -v`. `compileall`, `git diff --check`, `pip check` đạt; không thêm dependency.

**CHƯA KIỂM THỬ TRONG PHIÊN NÀY:** truy vấn lại Supabase, đo dung lượng/`last_success_at` hiện tại, migration hoặc phục hồi runner trên Supabase thật, Compare bằng trình duyệt với kết nối thật, cập nhật từ workflow thật tới trang đang mở. Môi trường thiếu `DATABASE_URL` và GitHub hiện chưa có workflow run. Backfill đã được người vận hành xác nhận thành công; không gọi các kiểm thử mô phỏng là bằng chứng chạy cloud. Bản sửa chưa commit/push tự động; không sửa LaTeX.

### Ảnh minh chứng và cách chụp

Đã dùng Chrome kiểm tra dashboard chạy thật với các bảng tổng hợp lịch sử, không có tràn ngang ở khung laptop. Ảnh **dữ liệu lịch sử thật** dưới đây dùng khung 1440 × 1050:

- [Tổng quan: KPI, số lượng theo năm và kết luận nhanh](outputs/charts/dashboard_final/history_overview.png)
- [Theo thời gian: xu hướng và đặc điểm theo tháng](outputs/charts/dashboard_final/history_time.png)
- [Theo khu vực: tổng số yêu cầu](outputs/charts/dashboard_final/history_geography.png)
- [Theo khu vực: yêu cầu trên 1.000 dân](outputs/charts/dashboard_final/history_geography_rate.png)

Ảnh chụp màn hình chỉ là phần đang hiển thị; có thể cuộn xuống xem chú giải/cách tính. Không tạo ảnh Compare hoặc ảnh Actions thành công khi chưa có kết nối/bằng chứng thật.

Mở dashboard bằng lệnh ở mục 6, truy cập địa chỉ localhost Streamlit in ra. Trên máy có `DATABASE_URL` (hoặc `.streamlit/secrets.toml`), chọn borough → ZIP → hai/ba địa chỉ trong Compare. Chụp nhãn hỗ trợ năm borough cùng phạm vi đã công bố, bảng tóm tắt, gợi ý hành động, hai biểu đồ và preview nguồn; chụp thêm borough chưa có dữ liệu và trường hợp 365 ngày không ghi nhận. Mở **Nguồn dữ liệu và phương pháp** để chụp phạm vi/lần đồng bộ. Dùng `Win + Shift + S` hoặc công cụ chụp trình duyệt. Với Actions, chỉ chụp run success thật cùng URL, đối chiếu `last_success_at` trên dashboard/`--report`.
