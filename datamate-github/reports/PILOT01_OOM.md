# Pilot 01: chẩn đoán PA không đổi

64/64 bản ghi có OutOfMemoryError, accepted=0; không có đáp án model nào được bổ sung. PA 0,340990 giữ nguyên vì baseline được bảo toàn. Không thể dùng lượt này để kết luận chất lượng hiểu câu hỏi của model.

GPU log: tổng 14,56 GiB, có tiến trình khác dùng khoảng 2,18 GiB. Chưa xác định tiến trình đó từ log. Notebook cũ khởi tạo CUDA ở kernel cha; đây là một nguồn có thể giữ VRAM trong lúc tiến trình inference chạy. Bản mới chuyển preflight sang tiến trình con ngắn hạn.

Đã sửa: prefill từng 256 token, SDPA, logits_to_keep=1; không bỏ token hoặc cắt rulebook. Ghi input/output tokens và peak allocated. Dừng ngay câu OOM đầu tiên, ghi error_counts/status, giữ kết quả baseline. Notebook thử 8 câu trước, cần kernel mới.

43 kiểm thử local đạt, gồm mô phỏng so greedy output giữa prefill nguyên và chia đoạn. Chưa chạy mô hình thật trên GPU với bản sửa; không tuyên bố OOM đã được giải quyết hoàn toàn hoặc PA sẽ tăng.

Tham chiếu API đúng phiên bản đang dùng: https://github.com/huggingface/transformers/blob/v4.57.6/src/transformers/models/qwen3/modeling_qwen3.py — forward hỗ trợ logits_to_keep và past_key_values.
