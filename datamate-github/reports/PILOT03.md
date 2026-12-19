# Pilot 03

46 kiểm thử local đạt. Chạy lại dữ liệu thật của câu sai pilot 02: kế hoạch revenue bị chặn; kế hoạch quantity đúng trả 69. Đây là kiểm thử bộ thực thi với kế hoạch được sửa thủ công, không phải kết quả LLM hay điểm PA mới.

Thêm metric quantity, unit bắt buộc, kiểm tra câu hỏi số lượng không được dùng doanh thu/số đơn. Bộ lọc phải có giá trị được nhắc trong câu hỏi và trong dữ liệu. Đơn giá chưa hỗ trợ nên bị chặn. Chỉ cộng số lượng khi dữ liệu cùng đơn vị yêu cầu, qty bằng base_qty; chưa hỗ trợ mọi quy đổi hoặc kết luận số 0 khi không có dòng bán.

Các chốt trên là quy tắc bảo thủ, chưa bảo đảm hiểu hết mọi cách nói. Không bật candidate thành bản thi. Giữ nguyên baseline 0.3.0; chưa có điểm GPU của pilot03. Chạy notebook mới trên cùng 8 câu và lưu `datamate-pilot03-results.zip`.

Đã khôi phục file nguồn bị thiếu từ ZIP đã phát hành, không ghi đè thư mục nguồn lồng bên trong do giải nén. ZIP phát hành mới chỉ lấy nguồn ở cấp chính, tests và reports; không lấy bản lồng, cache hoặc runs.
