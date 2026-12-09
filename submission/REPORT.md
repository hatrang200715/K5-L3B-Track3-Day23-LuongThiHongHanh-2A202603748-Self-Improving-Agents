# Báo cáo quyết định

## Điều kiện đo

| Mục | Ghi nhận |
|---|---|
| Mode và model thực dùng | _(điền)_ |
| Lý do chọn ngưỡng trước val | Chọn trước khi tạo ứng viên, trong khoảng cho phép của BENCHMARK: `min_net_gain = 4` (b − c ≥ 4 trên 40 cặp val, tương đương +10 pp — mức tăng ròng đủ rõ để không phải nhiễu đo); `max_broken = 2` (cho phép tăng ròng che nhiều nhất 2 bài bị làm hỏng); `max_token_increase_pct = 20` (chặn cách "cải thiện" bằng cách nhồi context); `require_significance = false`, `alpha = 0.10` (vẫn báo p và CI nhưng không loại ứng viên chỉ vì p; 40 cặp là mẫu nhỏ nên p rất dễ vượt 0.05); các ngưỡng cố định giữ nguyên: `max_protected_broken = 0`, `max_critical = 0`, `smoke_required = 3`. PREREG được khóa trước khi có ứng viên và không sửa sau khi chạy val. |
| Có dùng ứng viên mẫu hoặc sửa tay không | _(điền)_ |

## Bảng từ bằng chứng

Chạy `python run.py report-tables` để sinh bảng sau. Không sửa tay.

<!-- tables:auto -->
| Chỉ số | Kết quả |
|---|---|
| Cấu hình khóa, ứng viên và cụm dev | _(điền)_ |
| Dự đoán, bảng ghép cặp và thống kê | _(điền)_ |
| Token, quyết định và rollback | _(điền)_ |
<!-- /tables:auto -->

## Lập luận

| Mục | Phân tích |
|---|---|
| Mỗi câu thêm vào dựa trên bằng chứng dev nào (task_id, bạn thấy gì) | _(điền)_ |
| Quyết định là gì, mỗi lý do ứng với ngưỡng nào | _(điền)_ |
| Δpass và Δtoken: dự đoán so với đo thật | _(điền)_ |
| Bài nào đổi đạt/trượt, thuộc nhóm lỗi nào. Nêu ít nhất một bài bị làm hỏng (c), nếu không có ghi c = 0 | _(điền)_ |
| Val còn hạn chế gì (ít mẫu, thiên lệch khi chọn ứng viên) | _(điền)_ |
| Held-out so với val, chưa có thì ghi CHƯA ĐO | _(điền)_ |
| Bước tiếp theo và cách kiểm chứng | _(điền)_ |
