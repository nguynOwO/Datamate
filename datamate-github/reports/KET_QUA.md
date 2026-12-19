# Kết quả DataMate 0.3.0

Đo ngày 28/10/2026 trên CPU cục bộ. Bộ chấm local, không phải scorer chính thức. Không dùng cache, model hoặc API.

| Tập | Bản | Đúng | Sai | Abstain | PA |
|---|---|---:|---:|---:|---:|
| development (2525) | 0.2.0 | 672 | 0 | 1853 | 0.266139 |
| development (2525) | 0.3.0 | 861 | 0 | 1664 | 0.340990 |
| validation (475) | 0.2.0 | 175 | 0 | 300 | 0.368421 |
| validation (475) | 0.3.0 | 209 | 0 | 266 | 0.440000 |

## Phạm vi nâng cấp

- Kế hoạch xếp hạng sản phẩm/khách hàng/nhân viên; số đo số lượng quy đổi, doanh thu, số đơn hoặc lãi gộp.
- Nối danh mục theo mã để nhận diện sản phẩm và loại phí phục vụ khỏi xếp hạng. Không loại phí khỏi doanh thu toàn cửa hàng.
- Số lượng có bộ đọc riêng: không nhầm 1 bao 25kg thành 125. Lấy hệ số từ dữ liệu doanh nghiệp.
- Khách có mã được tách theo mã dù trùng tên; khách lẻ, kl, lẻ không xếp hạng ở bảng không mã.
- Lãi gộp dùng chi phí trên dòng bán; thiếu giá vốn không tự đoán.
- Bộ lọc nhóm hàng phải khớp danh mục; còn điều kiện chưa hiểu thì abstain.
- 33 kiểm thử đạt, có kiểm thử riêng cho các lỗi phát hiện ở development.

## Kiểm tra thay đổi từng câu

- development: {"0 -> 0": 1664, "1 -> 1": 672, "0 -> 1": 189}. Số câu giảm điểm: 0.
- validation: {"0 -> 0": 266, "0 -> 1": 34, "1 -> 1": 175}. Số câu giảm điểm: 0.

Chuyển 0 → 1 là từ bỏ qua sang đúng; 1 → −1 là từ đúng sang sai. Không chỉ đo độ phủ.

## Theo phép tính, toàn bộ bộ train (chẩn đoán)

| Phép tính | Đúng | Sai | Abstain |
|---|---:|---:|---:|
| aov | 59 | 0 | 0 |
| cancel_count | 70 | 0 | 0 |
| cancel_rate | 116 | 0 | 0 |
| gross_profit | 4 | 0 | 1 |
| group_revenue | 59 | 0 | 74 |
| no_plan | 0 | 0 | 1847 |
| order_count | 92 | 0 | 0 |
| peak_revenue_day | 108 | 0 | 0 |
| rank.customer.orders | 11 | 0 | 1 |
| rank.customer.revenue | 67 | 0 | 0 |
| rank.employee.revenue | 3 | 0 | 1 |
| rank.product.profit | 0 | 0 | 3 |
| rank.product.quantity | 79 | 0 | 3 |
| revenue | 302 | 0 | 0 |
| revenue_growth | 100 | 0 | 0 |

## Cách đánh giá và giới hạn

- Giữ split cố định 24 doanh nghiệp development / 6 validation. Sửa lỗi trên development rồi mới chạy validation, không tinh chỉnh theo nhãn validation trong lượt này.
- Một số schema từng được khảo sát trước chia tập; đây không phải thử nghiệm mù hoàn toàn. Validation đã được đo ở các phiên trước.
- Validation thiếu boolean, table, unanswerable. Xem split-audit.json; không kết luận khả năng xử lý các kiểu thiếu từ điểm validation.
- Chưa có điểm leaderboard, chưa chạy Docker hoặc máy BTC; chưa đo chạy lặp bản 0.3.0.
- Đây vẫn là bộ lập kế hoạch bằng grammar, chưa có LLM/fine-tuning. Điểm local tăng không chứng minh đã đạt điểm tối đa hay đủ thắng giải.
- Chưa giải đầy đủ công nợ, tồn kho, lô/hạn dùng, lịch âm, bộ lọc tùy ý, schema mới và quy tắc mới.
- Một số schema ánh xạ thiếu sẽ abstain; không dùng lỗi đọc dữ liệu làm bằng chứng unanswerable.
- Inference không đọc answers.jsonl, không có nhánh theo question_id/business_id; nguồn dữ liệu không bị sửa.

- Thời gian development, gồm đọc dữ liệu: 1207.9 giây.
- Thời gian validation, gồm đọc dữ liệu: 36.0 giây.

## Tái chạy và bước tiếp theo

run.ps1 và README.md hướng dẫn chạy. Kết quả từng câu và log: runs/v0.3.0 trên máy; không đóng gói dữ liệu/log vào ZIP hoặc Docker. compare_runs.py có thể so các phiên bản trên cùng split.

Bước GPU cần chốt tài nguyên trước: tích hợp model offline lập kế hoạch có cấu trúc, giữ các phép tính có kiểm tra ở đây. Chưa chọn/tải model, chưa sử dụng dịch vụ hoặc GPU thuê.

Notebook kaggle_start.ipynb đã chuẩn bị cho benchmark và GPU smoke test Qwen3-8B 4-bit; chỉ kiểm tra cú pháp, chưa chạy GPU. Kết quả bảng trên hoàn toàn từ bộ giải CPU, không gồm LLM.
