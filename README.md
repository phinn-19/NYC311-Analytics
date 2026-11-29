
# NYC 311 Analytics

### Urban Data Analytics & Rental Decision Support

An end-to-end data analytics project that transforms millions of NYC 311 service requests into interactive urban insights and address-level information for prospective renters.

[![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Streamlit](https://img.shields.io/badge/Streamlit-Dashboard-FF4B4B?logo=streamlit&logoColor=white)](https://streamlit.io/)
[![Plotly](https://img.shields.io/badge/Plotly-Visualization-3F4F75?logo=plotly&logoColor=white)](https://plotly.com/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-Database-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)
[![Supabase](https://img.shields.io/badge/Supabase-Cloud_Database-3FCF8E?logo=supabase&logoColor=white)](https://supabase.com/)
[![GitHub Actions](https://img.shields.io/badge/GitHub_Actions-Automation-2088FF?logo=githubactions&logoColor=white)](https://github.com/features/actions)
[![Apache Parquet](https://img.shields.io/badge/Apache_Parquet-Data_Storage-159AA8)](https://parquet.apache.org/)

**Live Dashboard:**  
[Explore NYC 311 Analytics](https://nyc311-analytics-e4fbfrdbkh8pksnfd3h5nh.streamlit.app)

---

## 1. Project Overview

NYC 311 Analytics là dự án phân tích và trực quan hóa dữ liệu đô thị dựa trên hệ thống NYC 311 Service Requests của thành phố New York.

Dự án kết hợp phân tích dữ liệu lịch sử quy mô lớn, xây dựng pipeline xử lý dữ liệu, lưu trữ trên cơ sở dữ liệu trực tuyến và phát triển dashboard tương tác hỗ trợ người dùng khám phá thông tin.

Thay vì chỉ dừng lại ở việc thống kê các yêu cầu dịch vụ công, dự án hướng đến một bài toán ứng dụng cụ thể: hỗ trợ người đang tìm kiếm nhà thuê tìm hiểu lịch sử các vấn đề đã được phản ánh tại khu vực hoặc địa chỉ mà họ quan tâm.

### Project at a Glance

| Metric | Value |
|---|---:|
| Historical service requests | 13,506,494 |
| Historical period | 2022–2025 |
| Complaint types | 238 |
| Boroughs | 5 |
| Monthly data partitions | 48 |
| Community districts | 59 |
| Median recorded closure time | 7.4 hours |
| Valid closure records | 98.4% |
| Rental comparison coverage | 12 ZIP codes |
| Published rental requests | 51,871 |
| Rental complaint categories | 4 |
| Data synchronization | Daily |

Historical analytics sử dụng snapshot cố định trong giai đoạn 2022–2025.

Các chỉ số Rental Comparison được ghi nhận tại thời điểm 29/11/2026 và có thể thay đổi sau những lần đồng bộ tiếp theo.

---

## 2. Business Problem

Khi tìm kiếm nhà thuê, người dùng thường tiếp cận các thông tin như:

- Giá thuê.
- Vị trí địa lý.
- Diện tích.
- Tiện ích xung quanh.
- Hình ảnh và mô tả căn hộ.

Tuy nhiên, những thông tin này chưa phản ánh đầy đủ lịch sử các vấn đề liên quan đến điều kiện sinh hoạt tại một địa chỉ.

Chẳng hạn:

- Tiếng ồn khu dân cư.
- Sưởi và nước nóng.
- Vệ sinh nhà ở.
- Hệ thống ống nước.

NYC 311 cung cấp dữ liệu về những vấn đề từng được người dân phản ánh. Nếu được tổ chức, xử lý và trực quan hóa phù hợp, nguồn dữ liệu này có thể trở thành thông tin tham khảo hữu ích trong quá trình tìm kiếm nhà thuê.

### Target Users

**Primary users**

Người đang tìm kiếm hoặc cân nhắc thuê nhà tại New York.

**Secondary users**

- Urban data analysts.
- Data visualization practitioners.
- Researchers and students.
- Người quan tâm đến dữ liệu và các vấn đề đô thị.

### Project Objective

Giúp người dùng trả lời các câu hỏi:

1. Số lượng yêu cầu NYC 311 thay đổi như thế nào?
2. Những nhóm phản ánh nào đóng góp vào sự thay đổi?
3. Các vấn đề thường xuất hiện vào thời điểm nào?
4. Các yêu cầu phân bố như thế nào theo khu vực?
5. Hồ sơ mất bao lâu để được đóng trên hệ thống?
6. Những vấn đề nào từng được phản ánh tại địa chỉ đang cân nhắc thuê?
7. Các phản ánh đó xuất hiện trong quá khứ hay gần đây?

Dự án hỗ trợ ra quyết định dựa trên dữ liệu, không trực tiếp chấm điểm chất lượng nhà ở hoặc thay thế việc kiểm tra thực tế.

---

## 3. Key Features

### Historical Analytics

Phân tích hơn 13.5 triệu yêu cầu dịch vụ NYC 311 trong giai đoạn 2022–2025.

- Interactive KPI cards.
- Annual and monthly trends.
- Complaint type analysis.
- Seasonal pattern analysis.
- Borough-level comparison.
- Community district choropleth maps.
- Population-normalized metrics.
- Recorded closure-time analysis.
- Interactive filters.

### Rental Address Comparison

Hỗ trợ người dùng khám phá lịch sử phản ánh tại các địa chỉ đã được thu thập và công bố.

- Lựa chọn borough và ZIP code.
- Tìm kiếm và so sánh tối đa ba địa chỉ.
- Lọc theo nhóm vấn đề.
- Xem toàn bộ lịch sử, 365 ngày hoặc 24 tháng gần nhất.
- So sánh số lượng yêu cầu theo từng nhóm phản ánh.
- Phân tích diễn biến theo ngày, tháng hoặc quý.
- Thống kê số ngày và số tháng có phản ánh.
- Gợi ý những vấn đề nên kiểm tra trước khi thuê.
- Đối chiếu dữ liệu nguồn.
- Xuất dữ liệu đang xem dưới dạng CSV.

### Automated Data Pipeline

- API-based data collection.
- Data cleaning and standardization.
- Geographic coverage management.
- Data quality validation.
- PostgreSQL upsert by unique request key.
- Scheduled data reconciliation.
- Synchronization monitoring.
- Capacity-aware geographic expansion.
- Streamlit data caching.

---

## 4. Technology Stack

| Layer | Technology | Purpose |
|---|---|---|
| Data Source | NYC Open Data, Socrata API | Thu thập dữ liệu yêu cầu dịch vụ |
| Programming | Python | Xử lý dữ liệu và phát triển hệ thống |
| Data Processing | Pandas, NumPy | Làm sạch, biến đổi và tổng hợp dữ liệu |
| Data Acquisition | Requests | Kết nối và truy vấn API |
| Analytical Storage | Apache Parquet, PyArrow | Lưu trữ dữ liệu lịch sử dạng cột |
| Analytical Engine | DuckDB | Phân tích dữ liệu Parquet cục bộ |
| Cloud Database | PostgreSQL, Supabase | Lưu dữ liệu Compare và metadata |
| Database Driver | Psycopg 3 | Kết nối Python với PostgreSQL |
| Visualization | Plotly | Xây dựng biểu đồ tương tác |
| Exploratory Analysis | Matplotlib, Seaborn | Phân tích và trực quan hóa trong notebook |
| Application | Streamlit | Phát triển dashboard |
| Styling | CSS | Tùy chỉnh giao diện ứng dụng |
| Automation | GitHub Actions | Tự động đồng bộ dữ liệu |
| Testing | unittest, Streamlit AppTest | Kiểm thử logic và giao diện |
| Deployment | Streamlit Community Cloud | Triển khai dashboard trực tuyến |
| Version Control | Git, GitHub | Quản lý mã nguồn |

---

## 5. System Architecture

Dự án sử dụng kiến trúc hai nhánh dữ liệu nhằm tách biệt phân tích lịch sử quy mô lớn và ứng dụng cần cập nhật dữ liệu định kỳ.

```mermaid
flowchart TD
    A["NYC Open Data / Socrata API"]

    A --> B["Historical Data Pipeline"]
    A --> C["Rental Data Pipeline"]

    B --> D["Raw Parquet"]
    D --> E["Cleaning & Feature Engineering"]
    E --> F["Processed Parquet"]
    F --> G["EDA & Aggregation"]
    G --> H["Precomputed Analytical Cache"]

    C --> I["Geographic Scope Planning"]
    I --> J["Data Collection & Staging"]
    J --> K["Cleaning & Quality Validation"]
    K --> L["PostgreSQL / Supabase"]

    M["GitHub Actions"] --> C

    H --> N["Streamlit Dashboard"]
    L --> O["Version-aware Data Cache"]
    O --> N

    N --> P["Overview"]
    N --> Q["Temporal Analysis"]
    N --> R["Geographic Analysis"]
    N --> S["Rental Address Comparison"]
```

### Historical Data Layer

Kho dữ liệu lịch sử chứa các yêu cầu được tạo từ ngày 01/01/2022 đến trước ngày 01/01/2026.

Dữ liệu được phân chia theo tháng và lưu dưới dạng Parquet với mục tiêu:

- Giảm dung lượng lưu trữ.
- Tăng hiệu quả đọc dữ liệu.
- Hỗ trợ phân tích theo từng khoảng thời gian.
- Hạn chế việc phải tải lại toàn bộ dataset.
- Phục vụ quá trình tái tạo kết quả nghiên cứu.

Các bảng tổng hợp được tính toán trước và lưu trong `outputs/tables/`.

Dashboard đọc các bảng tổng hợp này thay vì quét lại toàn bộ 13.5 triệu bản ghi mỗi khi người dùng thay đổi bộ lọc.

### Operational Data Layer

Dữ liệu Rental Comparison được lưu trên PostgreSQL thông qua Supabase.

Kho này quản lý:

- Service request records.
- Normalized addresses.
- Location keys.
- Geographic coverage.
- Scope membership.
- Synchronization history.
- Data quality metadata.

Phạm vi dữ liệu được mở rộng có kiểm soát theo borough và ZIP code.

Hai kho dữ liệu có mục đích riêng biệt. Dữ liệu Rental Comparison không phải phần dữ liệu còn lại sau khi làm sạch toàn bộ kho lịch sử.

---

## 6. Data Sources

### NYC 311 Service Requests

- Provider: NYC Open Data.
- Dataset: 311 Service Requests from 2020 to Present.
- Dataset ID: `erm2-nwe9`.
- Access method: Socrata Open Data API.

Dataset:

https://data.cityofnewyork.us/

API endpoint:

https://data.cityofnewyork.us/resource/erm2-nwe9.json

### Geographic and Population Data

Dữ liệu hỗ trợ phân tích địa lý bao gồm:

- NYC Community District boundaries.
- Borough population, Census 2020.
- Community district population reference data.

Các file địa lý được lưu trong `data/external/`.

```text
nyc_community_districts.geojson
nyc_borough_population_2020.csv
community_district_population_2020.csv
```

### Main Data Fields

| Field | Description |
|---|---|
| unique_key | Khóa định danh của yêu cầu |
| created_date | Thời điểm tạo yêu cầu |
| closed_date | Thời điểm đóng hồ sơ |
| complaint_type | Loại phản ánh |
| descriptor | Mô tả chi tiết |
| agency | Cơ quan phụ trách |
| status | Trạng thái hồ sơ |
| borough | Quận |
| incident_zip | ZIP code |
| incident_address | Địa chỉ ghi nhận |
| bbl | Borough, Block and Lot identifier |
| community_board | Địa bàn cộng đồng |
| latitude | Vĩ độ |
| longitude | Kinh độ |
| resolution_action_updated_date | Thời điểm cập nhật thông tin xử lý |

---

## 7. Data Coverage

### 7.1. Historical Dataset

| Year | Service Requests |
|---|---:|
| 2022 | 3,169,960 |
| 2023 | 3,224,723 |
| 2024 | 3,456,770 |
| 2025 | 3,655,041 |
| **Total** | **13,506,494** |

Phạm vi bao gồm toàn thành phố New York trong bốn năm nghiên cứu.

### 7.2. Rental Comparison Dataset

Dữ liệu Rental Comparison tập trung vào bốn nhóm phản ánh liên quan đến điều kiện nhà ở.

| Source Complaint Type | Vietnamese Description |
|---|---|
| HEAT/HOT WATER | Sưởi và nước nóng |
| Noise - Residential | Tiếng ồn khu dân cư |
| UNSANITARY CONDITION | Vệ sinh nhà ở |
| PLUMBING | Hệ thống ống nước |

### Geographic Coverage

| Borough | Published ZIP Codes |
|---|---|
| Manhattan | 10006, 10007, 10044 |
| Brooklyn | 11228, 11231 |
| Queens | 11004, 11362, 11377 |
| Bronx | 10464, 10475 |
| Staten Island | 10307, 10308 |

Tổng phạm vi: **12 ZIP codes across 5 boroughs**.

Dữ liệu được thu thập từ năm 2022 đến mốc dữ liệu đã công bố của từng phạm vi.

Tại thời điểm 29/11/2026:

| Metric | Value |
|---|---:|
| Published service requests | 51,871 |
| Synchronized ZIP codes | 12/12 |
| Inserted requests | 47 |
| Updated requests | 7 |

Thống kê thêm mới và cập nhật thuộc ngày 28/11/2026 UTC, không bao gồm backfill.

Các giá trị trên là snapshot minh chứng cho hệ thống đang hoạt động, không phải các giá trị cố định của ứng dụng.

---

## 8. Data Engineering Pipeline

### 8.1. Historical Data Pipeline

```mermaid
flowchart LR
    A["API"] --> B["Monthly Collection"]
    B --> C["Raw Parquet"]
    C --> D["Data Cleaning"]
    D --> E["Feature Engineering"]
    E --> F["Processed Parquet"]
    F --> G["Aggregated Tables"]
    G --> H["Dashboard"]
```

Quá trình xử lý dữ liệu lịch sử bao gồm:

- Thu thập dữ liệu theo từng tháng.
- Kiểm tra schema và số lượng bản ghi.
- Kiểm tra khóa `unique_key`.
- Kiểm tra phạm vi thời gian.
- Chuẩn hóa dữ liệu thiếu và placeholder.
- Chuẩn hóa borough, status và channel.
- Chuyển đổi kiểu dữ liệu ngày giờ.
- Kiểm tra trùng lặp.
- Tạo các biến phục vụ phân tích.
- Tổng hợp dữ liệu theo nhiều chiều.

Các biến phân tích được xây dựng gồm:

```text
year
month
weekday
hour
is_weekend
closure_valid
closure_hours
has_coordinates
```

### 8.2. Rental Data Pipeline

```mermaid
flowchart LR
    A["Scope Planning"] --> B["Source Count"]
    B --> C["Capacity Check"]
    C --> D["API Collection"]
    D --> E["Staging"]
    E --> F["Data Validation"]
    F --> G["Upsert"]
    G --> H["Publish Coverage"]
    H --> I["Compare Dashboard"]
```

Pipeline Rental Comparison thực hiện:

1. Xác định phạm vi borough, ZIP và complaint type.
2. Đếm số lượng dữ liệu trên nguồn.
3. Kiểm tra giới hạn tài nguyên.
4. Thu thập dữ liệu theo từng trang API.
5. Lưu dữ liệu staging và acquisition metadata.
6. Chuẩn hóa địa chỉ và các trường liên quan.
7. Kiểm tra khóa định danh, địa lý và phạm vi thời gian.
8. Loại trừ những bản ghi không đủ điều kiện Compare.
9. Thêm hoặc cập nhật dữ liệu theo `unique_key`.
10. Công bố phạm vi sau khi các bước kiểm tra hoàn tất.

Pipeline phân biệt hai hoạt động chính:

| Operation | Description |
|---|---|
| Backfill | Thu thập lịch sử cho phạm vi địa lý mới |
| Sync | Đối chiếu và cập nhật các phạm vi đã khởi tạo |

Việc đồng bộ sử dụng full reconciliation trong phạm vi địa lý đã đăng ký nhằm nhận cả yêu cầu mới và thay đổi của các yêu cầu cũ.

Không quét lại toàn bộ kho lịch sử 13.5 triệu bản ghi trong mỗi lần đồng bộ Compare.

---

## 9. Data Quality and Validation

Chất lượng dữ liệu là một phần của pipeline, thay vì chỉ được kiểm tra sau khi trực quan hóa.

### Validation Rules

- Kiểm tra tính duy nhất của `unique_key`.
- Kiểm tra tính đầy đủ của dữ liệu nguồn đã thu thập.
- Kiểm tra phạm vi ngày tạo yêu cầu.
- Đối chiếu borough và ZIP với phạm vi đăng ký.
- Kiểm tra complaint type.
- Chuẩn hóa địa chỉ.
- Giữ nguyên giá trị nguồn khi không đủ căn cứ suy diễn.
- Loại trừ địa chỉ không đủ điều kiện khỏi Compare.
- Đối chiếu số bản ghi hợp lệ và bị loại.
- Kiểm tra dung lượng trước khi mở rộng dữ liệu.
- Kiểm tra trạng thái công bố của từng geographic scope.

### Closure-Time Validation

Một bản ghi có thời gian đóng hợp lệ khi:

```text
closed_date is not null
AND closed_date >= created_date
AND closed_date <= source_snapshot
```

Thời gian đóng được tính bằng:

```text
closure_hours = closed_date - created_date
```

Chỉ những bản ghi hợp lệ mới được sử dụng để tính thống kê thời gian đóng.

### Failure Handling

Khi gặp lỗi kết nối, lỗi API, dữ liệu không đầy đủ hoặc vượt giới hạn tài nguyên, pipeline không tự động công bố phạm vi chưa được xác nhận.

Dashboard phân biệt trường hợp chưa đọc được dữ liệu với trường hợp không ghi nhận yêu cầu phù hợp.

Không sử dụng số 0 để thay thế dữ liệu chưa được thu thập hoặc chưa được xác nhận.

---

## 10. Analytical Methodology & Key Insights

Dự án sử dụng cách tiếp cận Overview to Detail, đi từ tổng quan toàn thành phố đến từng địa chỉ cụ thể.

### 10.1. Annual Trends

Tổng số yêu cầu tăng liên tục trong giai đoạn 2022–2025.

```text
Net change = Requests 2025 - Requests 2022

           = 3,655,041 - 3,169,960

           = 485,081 requests
```

Mức tăng trưởng:

```text
Growth rate = (485,081 / 3,169,960) × 100

            ≈ 15.3%
```

Insight:

Số yêu cầu tăng qua các năm nhưng mức tăng không đồng đều. Điều này đặt ra câu hỏi về những loại phản ánh đóng góp vào sự thay đổi chung.

### 10.2. Contribution to Net Growth

| Complaint Type | Change: 2025 vs. 2022 |
|---|---:|
| Illegal Parking | +171,314 |
| Noise - Residential | +86,300 |
| HEAT/HOT WATER | +51,556 |
| Combined contribution | +309,170 |

Ba nhóm trên đóng góp khoảng 63.74% vào mức tăng ròng toàn thành phố.

Phần đóng góp còn lại bao gồm cả những nhóm tăng và những nhóm giảm.

Dự án lựa chọn phân tích sâu tiếng ồn và sưởi/nước nóng vì hai vấn đề này vừa có mức tăng đáng chú ý, vừa phù hợp với nhu cầu của người thuê nhà.

### 10.3. Seasonality

Chỉ số mùa vụ được sử dụng để so sánh đặc điểm theo tháng giữa các năm có quy mô dữ liệu khác nhau.

```text
Seasonal Index =
Monthly Requests / Average Monthly Requests of the Same Year × 100
```

Interpretation:

- Index = 100: bằng mức trung bình.
- Index > 100: cao hơn mức trung bình.
- Index < 100: thấp hơn mức trung bình.

Kết quả trực quan cho thấy:

- Sưởi/nước nóng có quy luật mùa vụ rõ rệt, với giá trị cao hơn vào các tháng lạnh.
- Tiếng ồn khu dân cư có biến động khác nhau giữa các năm và không thể hiện quy luật lặp lại rõ như nhóm sưởi/nước nóng.

### 10.4. Geographic Analysis

Phân tích sử dụng hai thước đo:

```text
Total Requests
```

và:

```text
Requests per 1,000 Residents =
Total Requests / Census 2020 Population × 1,000
```

Brooklyn đứng đầu về tổng số yêu cầu, nhưng đứng thứ ba khi chuẩn hóa theo dân số.

Bronx đứng đầu về số yêu cầu trên 1,000 dân.

Điều này cho thấy việc sử dụng thước đo khác nhau có thể đem lại những góc nhìn khác nhau từ cùng một bộ dữ liệu.

Bản đồ choropleth bổ sung khả năng khám phá vị trí và phân bố không gian ở cấp địa bàn cộng đồng.

### 10.5. Recorded Closure Time

- Median recorded closure time: 7.4 hours.
- Valid closure records: 98.4%.

Trung vị được sử dụng vì ít nhạy cảm với các giá trị cực đoan hơn trung bình.

Thời gian đóng hồ sơ trên hệ thống không được diễn giải là thời gian vấn đề được sửa chữa hoàn toàn ngoài thực tế.

---

## 11. Dashboard Modules

Dashboard được tổ chức thành bốn trang chức năng.

### Overview

- Tổng số yêu cầu.
- Số loại phản ánh.
- Trung vị thời gian đóng.
- Tỷ lệ hồ sơ đóng hợp lệ.
- Biểu đồ tổng yêu cầu theo năm.
- Kết luận dựa trên bộ lọc hiện tại.

### Temporal Analysis

- Xu hướng yêu cầu theo tháng.
- So sánh các năm trên cùng trục tháng.
- Bộ lọc nhóm phản ánh.
- Khám phá quy luật lặp lại và biến động thời gian.

### Geographic Analysis

- So sánh theo borough.
- So sánh theo community district.
- Tổng số yêu cầu.
- Yêu cầu trên 1,000 dân.
- Interactive choropleth maps.
- Geographic tooltips.

### Rental Address Comparison

- Geographic coverage selection.
- Address search.
- Multi-address comparison.
- Time-range filtering.
- Complaint-level breakdown.
- Historical timeline.
- Complaint-day and complaint-month statistics.
- Rental inspection suggestions.
- Source records and CSV export.

[Open the Live Dashboard](https://nyc311-analytics-e4fbfrdbkh8pksnfd3h5nh.streamlit.app)

---

## 12. Rental Comparison: Example Use Case

Một người thuê đang cân nhắc hai địa chỉ thuộc Manhattan, ZIP 10044:

- 1 EAST LOOP ROAD.
- 10 RIVER ROAD.

### Full Historical Comparison

| Complaint Type | 1 EAST LOOP ROAD | 10 RIVER ROAD |
|---|---:|---:|
| Residential Noise | 5 | 10 |
| Unsanitary Condition | 1 | 0 |
| Heat / Hot Water | 0 | 0 |
| Plumbing | 0 | 0 |
| Total | 6 | 10 |

### Recent 365-Day Comparison

| Metric | 1 EAST LOOP ROAD | 10 RIVER ROAD |
|---|---:|---:|
| Recorded requests | 0 | 6 |
| Days with complaints | 0 | 6 |
| Months with complaints | 0 | 5 |

Đây là kết quả tại thời điểm chụp case study ngày 24/11/2026. Dữ liệu trực tuyến có thể thay đổi sau khi đồng bộ.

Kết quả cho thấy việc chỉ so sánh tổng số yêu cầu trong lịch sử là chưa đủ.

Người dùng cần xem thêm:

- Loại phản ánh.
- Thời điểm xuất hiện.
- Tính gần đây.
- Sự xuất hiện lặp lại theo ngày hoặc tháng.
- Nội dung phản ánh gốc.

Từ đó, người thuê có thể chủ động đặt câu hỏi và kiểm tra những vấn đề phù hợp trước khi đưa ra quyết định.

---

## 13. Repository Structure

```text
NYC311-Analytics/
│
├── .github/
│   └── workflows/
│       ├── kiem-tra-lich.yml
│       └── rental-sync.yml
│
├── .streamlit/
│   └── config.toml
│
├── dashboard/
│   ├── app.py
│   ├── compare.css
│   ├── interface.css
│   ├── build_dashboard_cache.py
│   ├── build_closure_cache.py
│   ├── refresh_data.py
│   └── run_refresh.ps1
│
├── data/
│   ├── external/
│   ├── metadata/
│   ├── raw/
│   ├── processed/
│   └── rental/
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
│   ├── rental_collect.py
│   ├── rental_quality.py
│   ├── load_rental_clean.py
│   ├── expand_coverage.py
│   └── rental_sample.py
│
├── tests/
│   ├── test_compare_mvp.py
│   ├── test_history_map.py
│   └── test_rental_pipeline.py
│
├── .gitignore
├── BACKFILL_COMPARE.md
├── requirements.txt
└── README.md
```

Đây là cấu trúc logic chính của dự án.

Các thư mục dữ liệu lớn như `data/raw/`, `data/processed/` và `data/rental/` được tạo hoặc bổ sung trong quá trình thu thập và xử lý dữ liệu, không được lưu toàn bộ trên GitHub.

Notebook Compare và các artifact phân tích bổ sung có thể được cung cấp riêng cùng bộ dữ liệu mẫu.

---

## 14. Getting Started

### Prerequisites

- Python 3.12, recommended.
- Git.
- Internet connection.
- Supabase PostgreSQL connection for Rental Comparison.
- NYC Open Data API access for collection and synchronization.

Không cần cấu hình PostgreSQL nếu chỉ sử dụng các trang phân tích lịch sử với bộ cache đã có.

### Step 1 — Clone the Repository

```bash
git clone https://github.com/phinn-19/NYC311-Analytics.git
cd NYC311-Analytics
```

### Step 2 — Create a Virtual Environment

Windows PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

macOS / Linux:

```bash
python3 -m venv .venv
source .venv/bin/activate
```

Nếu PowerShell chặn activation script, có thể cho phép thực thi trong phiên Terminal hiện tại:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy RemoteSigned
```

### Step 3 — Install Dependencies

```bash
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

Kiểm tra dependencies:

```bash
python -m pip check
```

### Step 4 — Configure Database Connection

Bước này chỉ cần thiết khi sử dụng Rental Comparison hoặc Rental ETL.

Tạo file:

```text
.streamlit/secrets.toml
```

Thêm cấu hình:

```toml
DATABASE_URL = "postgresql://postgres.PROJECT_REF:ENCODED_PASSWORD@POOLER_HOST:5432/postgres"
```

Thay các placeholder bằng thông tin PostgreSQL của Supabase project.

Sử dụng kết nối Supabase pooler phù hợp với môi trường triển khai. Các ký tự đặc biệt trong mật khẩu phải được URL-encoded khi đưa vào connection URI.

Ví dụ:

```text
@ → %40
# → %23
% → %25
```

Đối với các ETL scripts chạy từ Terminal, cấu hình thêm biến môi trường `DATABASE_URL`.

Windows PowerShell:

```powershell
$env:DATABASE_URL = "YOUR_POSTGRESQL_CONNECTION_URI"
```

macOS / Linux:

```bash
export DATABASE_URL="YOUR_POSTGRESQL_CONNECTION_URI"
```

Optional Socrata API token:

```powershell
$env:SOCRATA_APP_TOKEN = "YOUR_SOCRATA_APP_TOKEN"
```

Không đưa thông tin kết nối thật lên GitHub.

### Step 5 — Run the Dashboard

Từ thư mục gốc của dự án:

```bash
python -m streamlit run dashboard/app.py
```

Mở trình duyệt tại:

```text
http://localhost:8501
```

Nếu sử dụng kho Supabase đã được khởi tạo, không cần chạy lại backfill chỉ để mở dashboard.

Nếu sử dụng một Supabase project mới, cần khởi tạo dữ liệu Compare bằng pipeline trước khi sử dụng chức năng này.

---

## 15. Reproducing Historical Analytics

Các bước tái tạo dữ liệu lịch sử được tổ chức trong ba notebooks.

### Data Collection

```text
notebooks/01_data_collection.ipynb
```

- Kiểm tra metadata.
- Kết nối Socrata API.
- Đếm yêu cầu theo tháng.
- Thu thập dữ liệu theo 48 monthly partitions.
- Lưu raw Parquet.
- Thu thập dữ liệu địa lý.

Biến `RUN_FULL_DOWNLOAD` được giữ ở trạng thái `False` để tránh vô tình tải lại toàn bộ dataset.

Chỉ bật khi cần tái tạo dữ liệu lịch sử đầy đủ.

### Data Cleaning

```text
notebooks/02_data_cleaning.ipynb
```

- Data standardization.
- Missing-value handling.
- Duplicate checking.
- Date parsing.
- Feature engineering.
- Processed Parquet generation.

### Exploratory Data Analysis

```text
notebooks/03_eda_visualization.ipynb
```

- Descriptive analysis.
- Complaint analysis.
- Temporal analysis.
- Seasonal analysis.
- Spatial analysis.
- Recorded closure-time analysis.
- Agency and channel analysis.

### Build Analytical Cache

Sau khi có đầy đủ dữ liệu processed:

```bash
python dashboard/build_dashboard_cache.py
python dashboard/build_closure_cache.py
```

Các bảng tổng hợp chính được lưu trong:

```text
outputs/tables/
```

Bao gồm:

```text
dashboard_request_cube.parquet
dashboard_time_cube.parquet
dashboard_board_cube.parquet
dashboard_agency_cube.parquet
dashboard_closure_filters.parquet
dashboard_closure_monthly.parquet
closure_overall_summary_final.parquet
```

Nếu các bảng cache cần thiết đã có trong repository thì không bắt buộc phải thu thập lại toàn bộ 13.5 triệu dòng để chạy dashboard lịch sử.

Dữ liệu tải lại từ API có thể khác snapshot nghiên cứu ban đầu do nguồn tiếp tục được cập nhật.

---

## 16. Running the Rental Data Pipeline

Các lệnh dưới đây chạy từ thư mục gốc dự án và yêu cầu `DATABASE_URL` hợp lệ.

### Check Published Data

Kiểm tra trạng thái dữ liệu hiện tại:

```bash
python src/load_rental_clean.py --report
```

Báo cáo cung cấp:

- Published geographic scopes.
- Source and stored record counts.
- Location counts.
- Data quality verification.
- Coverage timestamps.
- Synchronization status.
- Database size.

Lệnh này chỉ đọc PostgreSQL và không tải lại dữ liệu từ API.

### Synchronize Existing Coverage

```bash
python src/load_rental_clean.py --sync
```

Pipeline đối chiếu các phạm vi đã được khởi tạo và cập nhật dữ liệu mới hoặc dữ liệu cũ có thay đổi.

### Plan the Initial Five-Borough Coverage

```bash
python src/load_rental_clean.py --plan-mvp --budget-mb 400
```

Lập kế hoạch cho phạm vi MVP gồm một ZIP tại mỗi borough.

### Backfill Initial Coverage

```bash
python src/load_rental_clean.py --backfill-mvp --budget-mb 400
```

Chỉ sử dụng khi cần khởi tạo hoặc tiếp tục phạm vi MVP còn thiếu.

### Plan a New Geographic Scope

Ví dụ lập kế hoạch cho một ZIP cụ thể:

```bash
python src/load_rental_clean.py --borough MANHATTAN --zip 10007
```

Lệnh này thực hiện kiểm tra và ước lượng trước khi backfill.

### Backfill a Geographic Scope

```bash
python src/load_rental_clean.py --backfill --borough MANHATTAN --zip 10007
```

Chỉ thực hiện khi:

- Có nhu cầu mở rộng hoặc tái tạo phạm vi.
- Đã kiểm tra dung lượng.
- Có quyền ghi vào database.
- Không có pipeline khác đang đồng bộ.

### Plan Coverage Expansion

```bash
python src/expand_coverage.py --budget-mb 190 --max-new 2
```

Lập kế hoạch mở rộng tối đa hai phạm vi mới dựa trên dữ liệu nguồn và ngân sách dung lượng.

### Apply Coverage Expansion

```bash
python src/expand_coverage.py --apply --budget-mb 190 --max-new 2
```

Các giá trị trên là ví dụ cấu hình, không phải yêu cầu bắt buộc của hệ thống.

Sau khi hoàn tất, sử dụng `--report` để xác nhận trạng thái dữ liệu.

### Generate an Exploratory Rental Sample

```bash
python src/rental_sample.py
```

Output:

```text
outputs/tables/rental_sample.csv
```

Script này tạo dữ liệu khám phá từ ba BBL được cấu hình trong mã nguồn.

Đây là exploratory sample, không phải toàn bộ dữ liệu Compare và không đại diện cho tất cả 12 ZIP.

---

## 17. Automated Data Synchronization

Dự án sử dụng GitHub Actions để duy trì dữ liệu Rental Comparison.

Workflow:

```text
.github/workflows/rental-sync.yml
```

Configured schedule:

```yaml
schedule:
  - cron: '17 12 * * *'
```

Lịch được cấu hình chạy hằng ngày lúc:

- 12:17 UTC.
- 19:17 Vietnam time.

Thời điểm thực thi thực tế có thể muộn hơn lịch cấu hình do cơ chế lập lịch của GitHub Actions và thời gian xử lý pipeline.

### Workflow Execution

```mermaid
flowchart TD
    A["Scheduled Trigger / Manual Dispatch"]
    A --> B["Checkout Repository"]
    B --> C["Setup Python"]
    C --> D["Install Dependencies"]
    D --> E["Run Tests"]
    E --> F["Verify Database Configuration"]
    F --> G["Diagnose PostgreSQL Connection"]
    G --> H["Reconcile Published Geographic Scopes"]
    H --> I["Validate & Update PostgreSQL"]
    I --> J["Generate Coverage Report"]
    J --> K["Upload Audit Artifacts"]
```

Workflow sử dụng:

```bash
python src/load_rental_clean.py --sync
python src/load_rental_clean.py --report
```

Các acquisition artifacts của workflow được lưu trong GitHub Actions với thời hạn retention 14 ngày.

### GitHub Actions Secrets

Trong GitHub repository:

```text
Settings
→ Secrets and variables
→ Actions
→ New repository secret
```

Cấu hình:

| Secret | Required |
|---|---|
| DATABASE_URL | Yes |
| SOCRATA_APP_TOKEN | Optional |

Workflow hỗ trợ chạy thủ công thông qua `workflow_dispatch`.

[View GitHub Actions](https://github.com/phinn-19/NYC311-Analytics/actions)

---

## 18. Dashboard Performance and Caching

Dự án sử dụng hai cơ chế tối ưu hiệu năng.

### Precomputed Historical Aggregates

Các bảng tổng hợp Parquet được xây dựng trước để:

- Giảm khối lượng dữ liệu phải đọc.
- Hạn chế việc tính toán lại.
- Hỗ trợ bộ lọc tương tác.
- Phù hợp với môi trường triển khai có tài nguyên giới hạn.

### Version-aware Compare Cache

Dữ liệu chi tiết Compare sử dụng Streamlit cache:

```python
@st.cache_data(ttl=300, show_spinner=False)
```

Cache key phụ thuộc vào:

- Data publication version.
- Selected borough.
- Selected ZIP code.

Phiên bản công bố được kiểm tra từ metadata trong PostgreSQL khi trang Compare chạy lại.

Khi dữ liệu công bố thay đổi, cache key thay đổi theo, cho phép dashboard truy vấn dữ liệu mới.

Nút **Làm mới dữ liệu** xóa cache truy vấn Compare và đọc lại dữ liệu đã được công bố.

Nút này không trực tiếp kích hoạt pipeline thu thập dữ liệu từ NYC Open Data.

Cache giúp giảm truy vấn lặp lại nhưng không thay thế kết nối PostgreSQL. Nếu không đọc được dữ liệu đã xác nhận, dashboard sẽ thông báo lỗi thay vì tạo ra kết quả giả định.

---

## 19. Cloud Deployment

Dashboard được triển khai trên Streamlit Community Cloud.

### Deployment Configuration

| Setting | Value |
|---|---|
| Repository | phinn-19/NYC311-Analytics |
| Branch | main |
| Main file | dashboard/app.py |
| Dependencies | requirements.txt |
| Cloud database | Supabase PostgreSQL |

### Streamlit Secrets

Trong phần Settings / Secrets của ứng dụng, cấu hình:

```toml
DATABASE_URL = "YOUR_POSTGRESQL_CONNECTION_URI"
```

GitHub Actions Secrets và Streamlit Secrets là hai môi trường cấu hình riêng biệt.

GitHub Actions sử dụng thông tin kết nối để cập nhật dữ liệu.

Streamlit Cloud sử dụng thông tin kết nối để đọc dữ liệu và phục vụ dashboard.

Khi mã nguồn trên nhánh triển khai được cập nhật, Streamlit Cloud có thể triển khai phiên bản mới mà không cần thay đổi URL ứng dụng.

Live application:

https://nyc311-analytics-e4fbfrdbkh8pksnfd3h5nh.streamlit.app

---

## 20. Testing

Chạy toàn bộ test suite:

```bash
python -m unittest discover -s tests -v
```

Các nhóm kiểm thử bao gồm:

- Rental data collection.
- Data validation.
- Geographic coverage.
- Synchronization failure handling.
- Address normalization.
- Compare filtering.
- Historical geography.
- Population-normalized metrics.
- Missing-data behavior.
- Database error handling.

Kiểm tra cú pháp Python:

```bash
python -m compileall src dashboard tests
```

Kiểm tra dependencies:

```bash
python -m pip check
```

Kiểm tra dữ liệu Compare thực tế:

```bash
python src/load_rental_clean.py --report
```

Unit tests và simulated application tests kiểm tra logic phần mềm.

Việc xác nhận hoạt động đầu cuối trên môi trường cloud cần đối chiếu thêm kết quả workflow, dữ liệu PostgreSQL và dashboard đã triển khai.

---

## 21. Security and Configuration

Các thông tin nhạy cảm được quản lý thông qua environment variables và deployment secrets.

Không commit:

```text
.env
.env.*
.streamlit/secrets.toml
.venv/
__pycache__/
.ipynb_checkpoints/
logs/
```

Không hard-code:

- Database passwords.
- PostgreSQL connection strings.
- API credentials.
- Access tokens.

Kết nối PostgreSQL sử dụng SSL.

Khi triển khai thực tế, nên sử dụng quyền database phù hợp với từng tác vụ:

- Dashboard: read-only access.
- ETL: quyền đọc và ghi cần thiết cho pipeline.

---

## 22. Limitations

### Data Representation

NYC 311 phản ánh những yêu cầu đã được ghi nhận trên hệ thống, không đại diện cho toàn bộ vấn đề tồn tại trong thành phố.

Một người có thể gửi nhiều yêu cầu.

Nhiều yêu cầu có thể liên quan đến cùng một sự việc.

### Geographic Coverage

Historical Analytics bao phủ toàn thành phố trong giai đoạn nghiên cứu.

Rental Comparison chỉ bao phủ những ZIP đã hoàn thành backfill và được công bố.

Dữ liệu Compare hiện không đại diện cho toàn bộ địa chỉ tại New York.

### Population Normalization

Dân số Census 2020 được sử dụng làm mẫu số tham chiếu.

Chỉ số yêu cầu trên 1,000 dân không phải tỷ lệ người dân gặp vấn đề hoặc tỷ lệ người dân đã gửi phản ánh.

### Closure-Time Interpretation

Recorded closure time phản ánh thời gian đóng hồ sơ trên hệ thống.

Không khẳng định vấn đề đã được sửa chữa ngoài thực tế.

### Address-Level Interpretation

Số lượng phản ánh có thể bị ảnh hưởng bởi quy mô tòa nhà, số người sinh sống, hành vi phản ánh và phạm vi dữ liệu.

Không ghi nhận yêu cầu không đồng nghĩa địa chỉ không tồn tại vấn đề.

### Infrastructure

Dự án sử dụng tài nguyên cloud có giới hạn.

Việc mở rộng phạm vi thu thập cần được kiểm tra dung lượng, hiệu năng và khả năng đồng bộ trước khi thực hiện.

---

## 23. Future Improvements

- Mở rộng phạm vi ZIP code.
- Tối ưu truy vấn PostgreSQL theo địa chỉ.
- Xây dựng cơ chế snapshot dự phòng khi database mất kết nối.
- Bổ sung các chỉ số theo quy mô tòa nhà nếu có dữ liệu phù hợp.
- Tích hợp dữ liệu giá thuê.
- Kết hợp dữ liệu building violations và housing inspections.
- Bổ sung khả năng phân tích không gian chuyên sâu.
- Cải thiện monitoring và data pipeline observability.
- Phát triển trải nghiệm dashboard trên thiết bị di động.

---

## 24. Project Outcomes

NYC 311 Analytics demonstrates an end-to-end data workflow:

```text
Data Acquisition
    → Data Cleaning
    → Data Validation
    → Data Storage
    → Exploratory Data Analysis
    → Interactive Visualization
    → Cloud Deployment
    → Automated Synchronization
```

Dự án kết hợp các kỹ năng:

- Data Analytics.
- Data Engineering.
- SQL and Relational Databases.
- Exploratory Data Analysis.
- Data Visualization.
- Geospatial Analytics.
- ETL Pipeline Development.
- Data Quality Management.
- Dashboard Development.
- Workflow Automation.
- Cloud Deployment.

Mục tiêu cuối cùng là chuyển đổi dữ liệu mở thành thông tin có thể khám phá và ứng dụng vào quá trình ra quyết định.

---

## 25. References

- [NYC Open Data](https://data.cityofnewyork.us/)
- [NYC 311](https://portal.311.nyc.gov/)
- [Socrata Open Data API](https://dev.socrata.com/)
- [United States Census Bureau](https://www.census.gov/)
- [Python](https://www.python.org/)
- [Pandas](https://pandas.pydata.org/)
- [Apache Parquet](https://parquet.apache.org/)
- [DuckDB](https://duckdb.org/)
- [PostgreSQL](https://www.postgresql.org/)
- [Supabase](https://supabase.com/)
- [Plotly](https://plotly.com/python/)
- [Streamlit](https://streamlit.io/)
- [GitHub Actions](https://github.com/features/actions)

---

## Author

**phinn-19**

GitHub: https://github.com/phinn-19

Repository: https://github.com/phinn-19/NYC311-Analytics

Live Dashboard: https://nyc311-analytics-e4fbfrdbkh8pksnfd3h5nh.streamlit.app

---

**NYC 311 Analytics — Turning urban data into actionable insights.**
