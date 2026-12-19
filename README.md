# DataMate baseline 0.3.0 chạy CPU

Bản đầu để phát triển và đo điểm local. Chưa phải giải pháp hoàn chỉnh để tranh giải.
Không có model học máy ở phiên bản này: số tham số inference bằng 0, không có bước train hoặc model weights. Bộ hiểu câu hỏi là grammar bảo thủ; câu chưa hỗ trợ trả abstain.

## QLoRA: Pilot 05

Notebook `kaggle_qlora.ipynb` tạo dữ liệu development, smoke/train adapter 8B và so sánh A/B trên validation. Xem `reports/PILOT05.md`. GPU chưa được chạy; chưa có điểm PA mới.

## Thử nghiệm: Pilot 04

Mở `kaggle_llm_pilot.ipynb` để chạy baseline 0.3.0 → phần mở rộng `grounded_experiment.py` → model offline trên tối đa 64 câu còn abstain. Hướng dẫn và kết quả local ở `reports/PILOT04.md`. `predict.sh` và `run.ps1` vẫn chạy baseline gốc; bản ghép đang được đánh giá, chưa thay thế bản nộp thi.

## Bắt đầu trên máy hiện tại

Mở PowerShell trong thư mục này:

    .\run.ps1 -Partition validation

Script tự tìm môi trường `.venv` cục bộ, nếu không có thì dùng `python` trong PATH.
Để đổi vị trí bộ dữ liệu:

    .\run.ps1 -Data "D:\datasets\train" -Partition development

Trên môi trường Python 3.12 độc lập, cài dependencies trước:

    python -m pip install -r requirements.txt

Các lệnh Python tương đương:

    python baseline.py --data PATH_TO_SPLIT --output runs/submission.jsonl --logs runs/logs
    python evaluate.py --data PATH_TO_TRAIN --predictions runs/submission.jsonl --report runs/score.json

Không gửi kết quả train/validation lên leaderboard. Chạy riêng trên dữ liệu public khi bạn có bộ đó.

## Đã triển khai

- Khám phá CSV, các sheet XLSX và các bảng SQLite; SQLite mở read-only.
- Ánh xạ cột bằng tên và mô tả trong README; không có nhánh theo business_id hoặc question_id.
- Đọc tiêu đề nằm sau các dòng mô tả, tiền dạng Việt Nam, ngày Excel.
- Ghép header đơn hàng với dòng hàng bằng mã đơn và kiểm tra quan hệ many-to-one.
- Bỏ subtotal rõ ràng; xử lý ô metadata trống trong nhóm đơn.
- Loại đơn hủy/trả khỏi doanh thu, kể cả đơn có dòng số lượng âm.
- Bỏ dòng xuất trùng trong cùng đơn; giữ dòng trùng ở bảng không có mã đơn.
- Hiểu một số câu đơn giản về doanh thu, số đơn hợp lệ, số đơn hủy, tỷ lệ hủy, giá trị trung bình đơn.
- Tìm ngày có doanh thu cao nhất trong một kỳ; nếu nhiều ngày đồng hạng thì abstain.
- Tính phần trăm tăng/giảm doanh thu theo tháng trước hoặc cùng kỳ năm trước. Tháng đang dở so cùng số ngày; tháng có năm chỉ rõ so cả tháng.
- Thời gian: hôm nay/hôm qua, tuần này/tuần rồi, tháng này, tháng và quý có năm, ngày cụ thể, N ngày gần nhất, từ đầu năm.
- Kiểu JSON number/percent/date/unanswerable/abstain; kiểm tra phạm vi câu hỏi trước khi thực thi.
- Ghi từng câu vào submission.jsonl ngay sau khi xử lý để giữ kết quả khi bị dừng.
- Log kế hoạch, đáp án, thời gian xử lý câu; thời gian đọc dữ liệu nằm riêng trong ingestion.json.
- Bộ chấm local cho mọi loại đáp án và PA; không phải phần mềm chấm chính thức của BTC.

## Chưa hỗ trợ

- LLM, fine-tuning, tự động hiểu schema tùy ý.
- Nối bảng và bộ lọc tùy ý, công nợ, tồn kho, lãi ròng. Xếp hạng và lãi gộp mới hỗ trợ các trường hợp mô tả bên dưới.
- Tết/lịch âm, so sánh tùy ý giữa nhiều kỳ, ngành mới không khớp ánh xạ hiện có.
- Tự diễn giải rulebook khác bản train đã cung cấp. Logic hiện tại cài đặt một phần quy tắc của bản train.
- Chưa trả lời mọi câu hỏi số lượng bán; đã dùng số lượng quy đổi cho xếp hạng sản phẩm.
- Chưa sinh table/boolean. Đã sinh string/list cho xếp hạng.

Các trường hợp chưa hỗ trợ trả abstain. Lỗi parser không được dùng làm bằng chứng để trả unanswerable.
unanswerable hiện chỉ được sinh khi khoảng hỏi hoặc kỳ so sánh hoàn toàn ngoài khoảng dữ liệu được xác định.
Với bảng không có mã đơn, baseline chưa khẳng định được số đơn và sẽ abstain cho các phép tính cần mã đơn.
Trạng thái/định dạng không nhận diện được có thể khiến toàn bộ doanh nghiệp bị abstain; xem ingestion.json.

## Validation

split.json có 24 doanh nghiệp development và 6 doanh nghiệp validation.
Chia bằng SHA256 với seed cố định từ business_id, không đọc nhãn để chia.
Đây là chia theo doanh nghiệp, chưa phân tầng theo ngành hoặc kiểm thử leave-one-industry-out.
Tập validation hiện không có boolean, table, unanswerable; không dùng kết quả của tập này để kết luận về ba loại đó. Giữ nguyên split cũ để so sánh phiên bản; chưa tạo một tập mù mới sau khi xem dữ liệu.
Kiểm tra độ phủ bằng `python audit_split.py --data PATH_TO_TRAIN --split-file split.json --output reports/split-audit.json`.
Một số schema đã được xem trong bước khảo sát trước khi chia; không coi đây là thử nghiệm mù hoàn toàn.

    python make_split.py --data PATH_TO_TRAIN --output split.json
    python baseline.py --data PATH_TO_TRAIN --output runs/dev.jsonl --logs runs/dev-logs --split-file split.json --partition development
    python evaluate.py --data PATH_TO_TRAIN --predictions runs/dev.jsonl --report runs/dev-score.json --split-file split.json --partition development

Đổi development thành validation để đánh giá tập giữ lại.
Không sử dụng nhãn validation để fine-tune hay viết luật riêng.
evaluate.py mới đọc answers.jsonl; baseline.py không đọc file đó.
reports/ chứa kết quả đo trong phiên phát triển và giới hạn của phép đo.

## Các file chính

- baseline.py: đọc dữ liệu, parser câu hỏi, thực thi, CLI inference.
- analytics.py: kế hoạch phân tích, xếp hạng, lãi gộp và đối chiếu nhóm hàng.
- compare_runs.py: so từng câu giữa hai lần chạy, phát hiện giảm điểm trên cùng split.
- evaluate.py: chấm PA local, tách kết quả theo doanh nghiệp và loại đáp án.
- make_split.py và split.json: phép chia có thể tái tạo.
- audit_split.py: kiểm tra rò rỉ doanh nghiệp và các kiểu đáp án bị thiếu trong split; chỉ dùng cho đánh giá.
- tests/test_core.py: kiểm thử nghiệp vụ và chấm điểm.
- run.ps1: chạy local và chấm nếu dữ liệu có nhãn.
- predict.sh, Dockerfile: giao diện chạy offline theo đường dẫn của BTC.
- requirements.txt: dependencies của baseline.

Chạy kiểm thử:

    python -m unittest discover -s tests -v

Mặc định không dùng cache. Cache là tùy chọn để chạy lại nhanh nhưng có thể chiếm nhiều dung lượng; không dùng khi ổ đĩa ít trống. Chỉ dùng cache do chính bạn tạo, không nạp pickle nhận từ người khác.
Không đóng gói cache, nhãn train, dữ liệu doanh nghiệp hoặc báo cáo lỗi vào Docker.

## Docker

Docker chưa được build hoặc chạy trên máy phát triển hiện tại.
Dockerfile mặc định dùng Python CPU để phát triển, chưa phải xác nhận đáp ứng Docker guideline chính thức.
Trước khi nộp, lấy đúng base image BTC yêu cầu và kiểm thử trên máy phù hợp:

    docker build --build-arg BASE_IMAGE=ORGANIZER_BASE_IMAGE -t datamate-baseline .
    docker run --rm --network none -v /absolute/test:/data:ro -v /absolute/result:/result datamate-baseline

predict.sh đọc /data và ghi /result/submission.jsonl cùng /result/logs/.
Cần kiểm tra quyền ghi /result trên host. Image build có thể cần mạng để cài dependencies; inference không dùng mạng.
Khi tích hợp model, kiểm tra ngày công bố trước 01/10/2026, license, tổng tham số <=15B và CUDA theo guideline.
Kết quả đo CPU local không chứng minh đáp ứng giới hạn 6 giờ trên private test của BTC.

## Hướng nâng cấp

1. Dùng báo cáo lỗi và log abstain trên development để chọn nhóm câu hỏi tiếp theo.
2. Thêm parser ngữ nghĩa bằng model offline, xuất kế hoạch JSON với metric, period, filter, grouping và output_type.
3. Kiểm tra kế hoạch trước khi thực thi; không cho model trực tiếp đoán số tiền.
4. Mở rộng bộ phép tính có test nghiệp vụ. Chỉ sinh SQL/Python tự do trong môi trường giới hạn khi cần.
5. Đo PA và thời gian theo doanh nghiệp, hiệu chỉnh abstain; không lấy lời tự nhận "tự tin" của model làm xác suất.
6. Kiểm thử Docker với mạng tắt, dữ liệu chỉ đọc và chạy lại hai lần trước khi đóng băng.

Dữ liệu và luật tham khảo lấy từ bộ đề Zalo AI Challenge (`challenge.zalo.ai`). Không kèm bộ dữ liệu cuộc thi trong dự án.


## Thay đổi phiên bản 0.2.0

- Bỏ dòng tổng nhãn “Cộng”/“Tổng” khi không có mã đơn và số lượng; vẫn giữ mặt hàng có tên đó nếu là dòng bán thật.
- Nhận diện từ “hủy” trọn từ để không khớp nhầm “vận chuyển”; đơn đang vận chuyển tính như đang giao.
- Thêm peak_revenue_day và revenue_growth, giữ kiểm tra từ còn dư để không bỏ qua bộ lọc chưa hiểu.
- 20 kiểm thử nghiệp vụ; kết quả đo và so sánh với 0.1.4 trong reports/KET_QUA.md.
- Vẫn không có LLM, model weights hoặc fine-tuning; mọi sửa lỗi áp theo cấu trúc dữ liệu và ngữ nghĩa, không theo ID.

## Thay đổi phiên bản 0.3.0

- Thêm kế hoạch có cấu trúc `rank`: chiều sản phẩm/khách hàng/nhân viên, số đo số lượng/doanh thu/số đơn/lãi gộp, k và kỳ thời gian.
- Mã khách/sản phẩm là định danh khi có; hai mã trùng tên vẫn tách riêng. Không xếp khách lẻ, kể cả nhãn rút gọn `kl`, `lẻ` ở bảng không mã.
- Xếp sản phẩm theo số lượng cơ bản, bỏ phí phục vụ; ưu tiên cột số lượng quy đổi. Nếu không có cột đó, lấy hệ số từ bảng quy đổi hoặc README. Không suy hệ số từ chữ trên tên sản phẩm.
- Bộ đọc số lượng riêng không ghép chữ số trong đơn vị vào số lượng: `1 bao 25kg` là 1 bao.
- Lãi gộp dùng giá vốn trên dòng bán, không dùng giá vốn hiện tại của danh mục để tính ngược giao dịch cũ.
- Nhóm hàng được đối chiếu với danh mục. Không khớp nhóm, ánh xạ thiếu/mâu thuẫn, hoặc còn điều kiện chưa hiểu thì abstain. Tỷ trọng dùng doanh thu toàn cửa hàng làm mẫu số.
- Chưa có model học máy. Đây là mở rộng bộ thực thi có kiểm tra; không phải bằng chứng đã xây xong agent LLM hoặc đạt điểm tối đa.

Ví dụ câu đã có đường xử lý (cần dữ liệu phù hợp):

- “Top 3 mặt hàng bán chạy nhất tháng 1/2025 là gì?”
- “Khách nào mua nhiều đơn nhất tuần rồi?”
- “Nhân viên bán giỏi nhất tháng này là ai?”
- “Tổng lãi gộp tháng 1/2025 bao nhiêu?”
- “Nhóm cà phê chiếm bao nhiêu % doanh thu tháng này?”

Model offline nên được thêm sau bước thực thi này: chỉ sinh kế hoạch có cấu trúc, đối chiếu schema/định danh, rồi code tính số. Giới hạn 4 GB VRAM của máy hiện tại cần được cân nhắc trước khi tải trọng số hoặc fine-tune. Chưa chọn hoặc tải model, chưa dùng GPU/ dịch vụ trả phí.

## Bắt đầu trên Kaggle

Mở `kaggle_start.ipynb` trong Kaggle. Tạo notebook và các input ở chế độ riêng tư; thêm thư mục code đã giải nén cùng bộ train. Sửa `CODE_INPUT` và `TRAIN` theo đường dẫn input thực tế.

- Phần A chạy 33 kiểm thử, inference và chấm development/validation, không cần model.
- Phần B là bước kiểm tra GPU tùy chọn, dùng ứng viên Qwen3-8B 8.2B tham số ở NF4. Chưa phải lựa chọn cuối cùng và chưa tích hợp vào submission. Nguồn: https://huggingface.co/Qwen/Qwen3-8B
- Notebook mặc định không cài thư viện, tải model hoặc bật thử GPU. Các cờ tương ứng có hướng dẫn ngay trong notebook. Chỉ bật Internet khi chuẩn bị; inference nạp file local với chế độ offline.
- Code notebook đã kiểm tra cú pháp; chưa chạy notebook hoặc model trên Kaggle. Không khẳng định mức VRAM, thời gian hoặc điểm của model trước khi đo thực tế.
- Sau khi chạy, lưu lại `score.json` và `logs/run.json` của hai partition; nếu thử model, lưu thêm `gpu-smoke.json`.

Chạy thử nghiệm GPU trên Kaggle T4 miễn phí.

## LLM pilot 01 (thử nghiệm riêng, 29/10/2026)

Sau khi Kaggle đã tái hiện baseline và nạp được model, dùng `kaggle_llm_pilot.ipynb` thay cho smoke notebook cũ. Thêm ZIP code mới và model local; chạy 64 câu development trước. Notebook xuất `datamate-pilot01-results.zip` để phân tích lỗi.

`planner_protocol.py` xác thực kế hoạch; `llm_experiment.py` chỉ bổ sung câu abstain, không đọc nhãn và không sửa baseline gốc. Không bật LLM trong predict.sh/Docker hiện tại vì chưa đo PA và thời gian thực của pipeline mới. Core baseline vẫn là 0.3.0, báo cáo điểm trước vẫn nguyên giá trị; xem reports/LLM_PILOT.md cho trạng thái thử nghiệm mới.

41 kiểm thử local đạt (bao gồm model giả lập); GPU pilot chưa chạy. Không coi JSON hợp lệ hoặc verifier đồng ý là chứng minh đáp án đúng.
