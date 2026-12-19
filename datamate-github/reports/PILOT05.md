# Pilot 05 — QLoRA 8B

Chưa train GPU, chưa có kết quả PA của adapter. Không thay baseline nộp thi.

## Thiết kế

build_sft.py chỉ lấy câu thuộc development. Kế hoạch từ grammar/grounded được kiểm tra schema, thực thi rồi đối chiếu đáp án development. Không lấy câu chưa hỗ trợ để dạy model abstain. Đây là nhãn bạc: đúng kết quả chưa chứng minh đúng mọi ý nghĩa. Phạm vi học bị giới hạn bởi bộ thực thi hiện có; chưa học công nợ/tồn kho.

Chia thêm doanh nghiệp trong development làm internal eval; không dùng validation cho train hoặc chọn checkpoint. Train 1 epoch cố định, đánh giá PA A/B trên validation sau train. Không tối ưu lặp đi lặp lại theo kết quả validation.

QLoRA NF4 4-bit, rank 8, q_proj/v_proj, batch 1, accumulation 8, LR 1e-4. Chỉ dùng GPU 0 để tránh DataParallel không phù hợp. Độ dài tối đa 6144, không cắt im lặng: mẫu dài hơn bị loại và đếm trong tokenization.json. Nếu không có mẫu vừa, chương trình báo lỗi. Giảm độ dài có thể loại nhiều mẫu; cần xem báo cáo trước khi thay.

Loss chỉ tính trên JSON đáp án và EOS, không tính prompt/schema/rulebook. Prefix dùng cùng chat template với inference, enable_thinking=False. Adapter planner được tắt khi gọi verifier để verifier vẫn giữ hành vi model nền. Hai lượt model không phải bằng chứng độc lập về tính đúng.

## Chạy

Import kaggle_qlora.ipynb. Thêm ZIP code mới, train, Qwen3-8B đã lưu. Để CODE_INPUT=None, CODE_ZIP=None cho tự tìm; nếu có nhiều nguồn thì chọn đường dẫn thật trong Input. Thiếu PEFT thì dùng cell cài thư viện rồi restart và tắt Internet. Các bước train/inference dùng local_files_only.

1. Tạo dữ liệu, đọc report.json.
2. Smoke 1 bước trên tối đa 8 mẫu dài nhất; đây chỉ là kiểm tra vận hành. Nếu OOM, kiểm tra log lỗi và `tokenization.json`, chưa chạy full train.
3. Train 1 epoch từ model gốc, lưu trained/adapter. Smoke và full train chạy subprocess riêng để giải phóng GPU.
4. Chạy baseline+grounded trên validation; cùng 64 câu abstain được thử bằng model gốc rồi model+adapter. Giới hạn 7200 giây mỗi lượt; thời gian train và các bước CPU tính thêm. Kiểm tra hai lượt thực sự chạy cùng ID trước khi kết luận.
5. Xuất `datamate-pilot05-results.zip`. Save Version giữ outputs, đặc biệt `trained/adapter`; adapter cần model nền gốc, không thay thế weights nền.

Chưa kiểm chứng bộ nhớ/thời gian trên GPU Kaggle. Không hứa chạy vừa mọi GPU. Chưa kiểm tra Docker hoặc máy BTC. Theo luật đã cung cấp, phải kiểm kê toàn bộ tham số dùng inference, gồm adapter giữ riêng; quantization không giảm số tham số.

## Tài liệu API

- https://huggingface.co/docs/transformers/v4.57.1/en/main_classes/trainer
- https://huggingface.co/docs/peft/package_reference/peft_model

54 kiểm thử CPU đạt, bao gồm không lấy validation, loại kế hoạch tính sai, tách internal eval theo doanh nghiệp, loss masking và không cắt mẫu dài. Chưa test thực tế forward/backward GPU hoặc tokenizer model local.

## Kết quả tạo dữ liệu local

{
  "counts": {
    "seen": 2525,
    "accepted": 750,
    "unsupported": 1518,
    "invalid_or_unsupported_plan": 205,
    "execution_or_reference_rejected": 52,
    "train_rows": 650,
    "eval_rows": 100
  },
  "internal_eval_businesses": [
    "biz_109",
    "biz_118",
    "biz_123",
    "biz_129"
  ],
  "excluded_validation_businesses": [
    "biz_101",
    "biz_102",
    "biz_107",
    "biz_116",
    "biz_125",
    "biz_128"
  ],
  "metrics": {
    "revenue": 228,
    "cancel_count": 48,
    "quantity": 45,
    "aov": 69,
    "cancel_rate": 66,
    "order_count": 71,
    "rank": 130,
    "peak_revenue_day": 89,
    "gross_profit": 4
  },
  "note": "Grammar-derived, execution-checked silver labels. Correct result is not proof of semantic correctness. No unsupported->abstain targets."
}
