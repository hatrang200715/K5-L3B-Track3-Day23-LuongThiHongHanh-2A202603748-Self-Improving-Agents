# Báo cáo quyết định

## Điều kiện đo

| Mục | Ghi nhận |
|---|---|
| Mode và model thực dùng | Mock cho toàn bộ core (0 USD, không gọi mạng sau khi cài). Tên model trong trace là nhãn mặc định của mode mock (`qwen/qwen3-coder-30b-a3b-instruct`), không có lượt gọi model thật. Ledger `results/llm_usage.jsonl` 101 lượt, toàn bộ mode mock, tổng 0 USD. |
| Lý do chọn ngưỡng trước val | Chọn trước khi tạo ứng viên, trong khoảng cho phép của BENCHMARK: `min_net_gain = 4` (b − c ≥ 4 trên 40 cặp val, tương đương +10 pp — mức tăng ròng đủ rõ để không phải nhiễu đo); `max_broken = 2` (cho phép tăng ròng che nhiều nhất 2 bài bị làm hỏng); `max_token_increase_pct = 20` (chặn cách "cải thiện" bằng cách nhồi context); `require_significance = false`, `alpha = 0.10` (vẫn báo p và CI nhưng không loại ứng viên chỉ vì p; 40 cặp là mẫu nhỏ nên p rất dễ vượt 0.05); các ngưỡng cố định giữ nguyên: `max_protected_broken = 0`, `max_critical = 0`, `smoke_required = 3`. PREREG được khóa trước khi có ứng viên và không sửa sau khi chạy val. |
| Có dùng ứng viên mẫu hoặc sửa tay không | Không. Ứng viên v1 tự tạo từ `submission/idea.json` qua `propose` + `lock`; `results/candidate.json` ghi `used_example: false`, `edited_by_human: false`; diff chỉ thêm 1 dòng vào `system_prompt.md`. |

## Bảng từ bằng chứng

Chạy `python run.py report-tables` để sinh bảng sau. Không sửa tay.

<!-- tables:auto -->
| Chỉ số | Kết quả |
|---|---|
| Ứng viên | v1 |
| Tệp thay đổi | system_prompt.md |
| SHA-256 cấu hình v0 | 964ede15b100d6215f1234a16d2165c93deacaf6119de153417ed8f2e63e973c |
| SHA-256 cấu hình ứng viên | 11efb129521ef646842460ea610ca5551279337f43c90e3bb625d9a6fa689cb1 |
| Cụm dev | chunk:edge_empty (3), dedupe:edge_order (3), moving_average:edge_window (3) |
| Dự đoán Δpass | 15 pp |
| Dự đoán Δtoken | 8 % |
| Cùng đạt / cải thiện b / hồi quy c / cùng trượt | 14 / 7 / 6 / 13 |
| Hồi quy protected | 2 |
| Δpass | 2,50 pp |
| McNemar exact p | 1,0000 |
| Khoảng tin cậy 90 % | -12,50 đến 17,50 pp |
| Δtoken | 7,50 % |
| Quyết định | REJECT |
| Rollback | v0, smoke 3/3 |
<!-- /tables:auto -->

## Lập luận

| Mục | Phân tích |
|---|---|
| Mỗi câu thêm vào dựa trên bằng chứng dev nào (task_id, bạn thấy gì) | Lesson gồm 2 câu, mỗi câu dẫn về yêu cầu đọc được trong `issue.md` của 3 bài cụm `chunk:edge_empty`: `dev-chunk-50ce085b3a`, `dev-chunk-5a0b7d48d0`, `dev-chunk-f227677edf`. Câu 1 "Reject empty input and a nonpositive size before chunking" ← yêu cầu "Reject empty input and nonpositive size"; câu 2 "Keep the final partial batch when the items do not divide evenly by the size" ← yêu cầu "keep the final partial batch". Trace dev của cả 3 bài: qua test visible nhưng trượt ca evaluator với `failed_tags = ["edge_empty"]`. |
| Quyết định là gì, mỗi lý do ứng với ngưỡng nào | REJECT, mã thoát 1, với 3 lý do khớp `results/gate_report.json`: (1) tăng ròng b − c = 1 dưới `min_net_gain = 4`; (2) c = 6 vượt `max_broken = 2`; (3) 2 bài protected bị làm hỏng vượt `max_protected_broken = 0`. Các ngưỡng còn lại đạt: Δtoken +7,50% ≤ 20%, critical = 0, không xét alpha vì `require_significance = false`. Gate chạy 2 lần ra cùng quyết định, số liệu và mã thoát. |
| Δpass và Δtoken: dự đoán so với đo thật | Δpass: dự đoán +15 pp, đo thật +2,50 pp — lệch lớn vì lesson chỉ đúng trọng tâm cho họ chunk (3/7 bài flip sang đạt là chunk) nhưng làm hỏng 6 bài ở các họ khác; dự đoán không xét hồi quy chéo họ. Δtoken: dự đoán +8%, đo thật +7,50% — sát, vì thêm 1 dòng prompt ngắn tăng đều token trên mọi tác vụ. |
| Bài nào đổi đạt/trượt, thuộc nhóm lỗi nào. Nêu ít nhất một bài bị làm hỏng (c), nếu không có ghi c = 0 | c = 6 (khác 0): `val-normalize-name-3840694b19` (normalize_name, protected), `val-round-money-1df8f3af68` (round_money, protected), `val-normalize-name-95239f00a4` (normalize_name), `val-parse-ts-10e8fa469a` và `val-parse-ts-4d8fba89f8` (parse_ts), `val-merge-config-49cb7a0c98` (merge_config). Phía b = 7: 3 bài chunk (đúng cụm đích), 1 merge_config, 1 normalize_name, 1 parse_ts, 1 round_money. Hồi quy tập trung ở các họ không liên quan lesson — câu thêm vào prompt làm mock model phản ứng khác trên các nhóm tác vụ khác thay vì chỉ chunk. |
| Val còn hạn chế gì (ít mẫu, thiên lệch khi chọn ứng viên) | Val chỉ 40 tác vụ nên CI 90% rất rộng: [−12,50; 17,50] pp — cả mức cải thiện lớn lẫn hồi quy đều nằm trong khoảng, không thể kết luận. Chỉ đo 1 ứng viên nên không có bằng chứng về thiên lệch chọn-theo-val, nhưng nếu thử nhiều ứng viên rồi lấy bản tốt nhất thì điểm val kỳ vọng sẽ phình lên (winner's curse) và cần `val_b` để kiểm lại. p = 1,0 cũng cho thấy cặp b/c gần đối xứng, không phải bằng chứng cải thiện. |
| Held-out so với val, chưa có thì ghi CHƯA ĐO | CHƯA ĐO. Held-out do giảng viên đo sau freeze trên cả v0 và ứng viên đã khóa (xem `results/FREEZE.json`). |
| Bước tiếp theo và cách kiểm chứng | (1) Viết lại bài học thành skill riêng cho họ chunk thay vì câu chung trong prompt, để không đổi hành vi các họ khác; kiểm chứng bằng cách đo lại c = 0 trên `val_b` và dev. (2) Thử thêm ứng viên nhắm `dedupe:edge_order` và `moving_average:edge_window`, mỗi lần một thay đổi duy nhất, rồi kiểm lại trên `val_b` trên workspace bản sao để tránh thiên lệch chọn-theo-val. (3) Nếu sau đó vẫn c > 0 ở protected, giữ v0 và ghi nhận giới hạn. |
