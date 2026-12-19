# Pilot 04 — 29/10/2026

## Đã đo local

| Tập | Câu | PA trước | PA sau code | Đúng | Sai | Abstain |
|---|---:|---:|---:|---:|---:|---:|
| development | 2525 | 0.34099 | 0.367921 | 929 | 0 | 1596 |
| validation | 475 | 0.44 | 0.488421 | 232 | 0 | 243 |

Toàn bộ đáp án non-abstain của baseline được giữ nguyên. 52 kiểm thử đạt. Đây là bộ chấm local xấp xỉ luật BTC, chưa phải điểm leaderboard. Split validation được giữ nguyên, nhưng không phải blind tuyệt đối vì cấu trúc dữ liệu từng được khảo sát. Validation thiếu một số loại đáp án nên chưa đại diện mọi năng lực.

## Thay đổi

- Chuẩn hóa một số lỗi gõ và cách diễn đạt AOV.
- Nhận diện câu hỏi số lượng theo tên sản phẩm thật và đơn vị được hỏi, kiểm tra phạm vi còn lại trước khi thực thi.
- Gộp tên có/không dấu cho quantity khi không xung đột tên có dấu hoặc mã sản phẩm. Sửa trường hợp bỏ sót dòng bán; không gắn logic vào ID câu hỏi/doanh nghiệp.
- Chỉ cộng khi đơn vị rõ ràng, qty và base_qty thống nhất. Chưa hỗ trợ mọi quy đổi đơn vị, tồn kho, công nợ hoặc truy vấn tùy ý.
- Context LLM có thời gian do parser xác định, ví dụ quantity đủ unit, và chỉ đưa tên thực thể xuất hiện trong câu hỏi. Chưa có kết quả GPU của phiên bản này.

## Chạy Kaggle

1. Cập nhật input code bằng datamate-baseline.zip mới. Thêm train và model đã lưu vào Input.
2. Import kaggle_llm_pilot.ipynb mới, dùng phiên GPU sạch; chạy các cell theo thứ tự. Model tự tìm trong /kaggle/input, gồm cả Kaggle Models.
3. Notebook đo baseline, rồi grounded trên toàn bộ development; tiếp đó model thử tối đa 64 câu còn abstain, ngân sách 7200 giây kiểm tra giữa các câu. Tổng notebook còn có thời gian đọc dữ liệu/chạy baseline.
4. Tải /kaggle/working/datamate-pilot04-results.zip. score-grounded là phần code, comparison-llm là đóng góp riêng model. accepted không đồng nghĩa correct.

Đây là nhánh thử nghiệm. predict.sh vẫn dùng baseline gốc; chưa chạy Docker hoặc xác minh giới hạn 6 giờ trên máy BTC. Chưa fine-tune model. Không dùng đáp án validation/test để sinh câu trả lời.
