# LLM pilot 01 — 29/10/2026

## Kết quả chạy trên Kaggle

Kaggle development: 2.525 câu, đúng 861, sai 0, bỏ qua 1.664, PA 0,340990. Kết quả tổng và theo doanh nghiệp khớp local bản 0.3.0. Inference mất 288,093 giây.

Smoke test nạp/sinh model mất khoảng 73 giây; JSON trả metric revenue, thời gian đúng, nhưng type sum không nằm trong giao thức đáp án. Điều này xác nhận cần kiểm tra ý nghĩa/schema, không chỉ JSON parse.

## Đã phát triển

- planner_protocol.py: JSON nghiêm ngặt, từ chối khóa lạ/trùng, metric/type không khớp, ngày sai, rank sai, filter không có trong dữ liệu. Không chạy mã model sinh.
- llm_experiment.py: nạp model local 4-bit; chỉ bổ sung các câu baseline abstain, mặc định 64 câu development lấy mẫu cố định. Không đọc nhãn. Một lượt đề xuất kế hoạch, một lượt kiểm tra ngữ nghĩa, rồi giữ đáp án ứng viên riêng.
- Các phép tính có sẵn được tái sử dụng. Model không tự trả số tiền và không được thay thế câu baseline đã trả lời.
- Log lưu proposal, verifier, lỗi, kết quả và thời gian. JSON sai cũng được giữ trong log.
- kaggle_llm_pilot.ipynb: phát hiện input hoặc dùng đường dẫn chỉ định, chạy baseline, chạy pilot, chấm PA, so từng câu và đóng gói kết quả.
- 41 kiểm thử local đạt, gồm kiểm thử tích hợp với model giả lập. Mọi ô Python notebook được kiểm tra cú pháp.

## Chưa được xác minh

Chưa chạy pipeline mới trên GPU hoặc trọng số thực ở bước này. Chưa có điểm PA của model; không dùng điểm baseline làm điểm pipeline LLM. Chưa fine-tune. Chưa benchmark private/Docker.

Hai lượt cùng model không phải hai nguồn kiểm chứng độc lập. Model vẫn có thể bỏ điều kiện và verifier vẫn có thể đồng ý sai. Vì vậy cần chấm pilot trước khi dùng rộng. Câu vượt context được bỏ qua thay vì cắt âm thầm rulebook; giới hạn thời gian chỉ kiểm tra giữa các câu, chưa dùng làm cơ chế dừng cứng trong bản thi.

Phép tính đang hỗ trợ chưa bao gồm công nợ/tồn kho/lịch âm, so nhiều kỳ hay mọi filter. Tăng model không tự mở rộng bộ thực thi. Chưa nộp cuộc thi, thuê GPU hoặc tải trọng số từ máy local.

## Chạy tiếp

Import kaggle_llm_pilot.ipynb vào một kernel mới. Thêm ZIP code mới, dữ liệu train và model local. Nếu tự tìm được nhiều đường dẫn, điền CODE_INPUT/CODE_ZIP, TRAIN, MODEL_PATH. Không chạy smoke notebook đồng thời vì có thể giữ model khác trong VRAM.

Chạy lần lượt, giữ limit 64 và partition development. Kết quả đóng gói vào `datamate-pilot01-results.zip` gồm score-before/after, comparison, log và môi trường. Chưa chạy validation cho đến khi chốt phương án trên development.
