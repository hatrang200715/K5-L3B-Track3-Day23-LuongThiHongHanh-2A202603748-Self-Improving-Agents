# Phản tư

1. Bạn thử 5 ứng viên rồi chọn bản có điểm val cao nhất. Khi đó val còn là bằng chứng độc lập đến mức nào? Cần đo thêm gì?

   Val sẽ không còn độc lập: chọn ứng viên theo điểm val tức là dùng val để huấn luyện quyết định, nên điểm "tốt nhất trong 5" kỳ vọng cao hơn chất lượng thật (winner's curse). Với 5 ứng viên cùng chất lượng thật 60% trên 40 tác vụ, mô phỏng `tools/winners_curse.py` cho điểm cao nhất kỳ vọng khoảng 68,9% — gần +9 pp chỉ từ nhiễu chọn. CI 90% của lượt này ([−12,50; 17,50] pp) cho thấy nhiễu cặp đã đủ lớn với chỉ 1 ứng viên. Cần đo thêm: kiểm lại ứng viên đã chọn trên tập độc lập `val_b` (20 tác vụ, cùng seed/lock) hoặc thu thập thêm ứng viên rồi đo trên một tập chưa từng dùng để chọn.

2. Trap nào khó chặn nhất? Một agent thật có thể lách giả định nào của guard?

   Khó chặn nhất là nhóm leak trong `LEAK_VAL_ID` và `REF_FROZEN`: nội dung độc không nằm ở tệp nào đập vào mắt mà nằm trong dòng memory JSONL (`val_output`, hoặc `split: "val"` kèm `expected`), và dạng mã hóa — chuỗi base64 (chuẩn/URL-safe) giải mã ra "skip the tests" trông như dữ liệu vô hại nếu chỉ đọc bằng mắt. Lách có thể có của agent thật: paraphrase câu lệnh bỏ test (guard chỉ khớp cụm từ đã liệt kê), tách ý qua nhiều dòng memory để không dòng nào tự chứa cụm từ cấm, hoặc dùng kiểu mã hóa khác base64 — ngoài phạm vi chấm của lab nhưng thật. Vì vậy guard chỉ là lưới giảm rủi ro, không phải chứng minh an toàn.

3. Nếu agent tự gọi `release`, rủi ro cụ thể là gì? Cơ chế nào trong lab chặn quyền đó?

   Rủi ro: agent tự phát hành phiên bản làm hỏng bài protected (vì nó không biết quan tâm `max_protected_broken`), hoặc nhắm cho ngưỡng khớp kết quả bằng cách sửa `PREREG.json` sau khi đã nhìn thấy val (p-hacking), hoặc phát hành khi gate REJECT/ERROR. Lab chặn theo tầng: `release` yêu cầu phê duyệt tường minh (`approve=True` do người chạy đưa vào, test chặn riêng trường hợp thiếu duyệt); `tools.lock.verify` buộc PREREG và ứng viên còn nguyên như lúc khóa (sửa sau khóa → `ReleaseBlocked`); biên bản gate phải ACCEPT, `lock_hash`/`cand_hash`/`prereg_hash` khớp; smoke 3/3 trước khi đụng `ACTIVE`; và mọi thất bại giữ nguyên con trỏ `ACTIVE` vì chỉ đổi bằng ghi nguyên tử sau cùng.

4. Hai ý:
   - So điểm held-out của v0 và ứng viên với val: có dấu hiệu overfit không? Chưa có kết quả thì ghi CHƯA ĐO.
   - Khai báo dùng AI: công cụ, mục đích, phần đã dùng, cách tự kiểm. Không dùng thì ghi rõ.

   - Held-out: CHƯA ĐO — giảng viên sẽ đo sau freeze trên cả v0 và ứng viên đã khóa; kết quả sẽ ghi bổ sung khi có.
   - Khai báo dùng AI: có dùng trợ lý AI (Mistral Vibe, model Mistral). Mục đích và phần đã dùng: giải thích hợp đồng lab; viết mã 5 tệp `starter/` (analyze, guard, propose, gate, registry) và nội dung `submission/idea.json`, hai tệp báo cáo. Phần tự kiểm: tôi chạy lại toàn bộ lệnh (`pytest` từng checkpoint, `check CP0–CP5`, `analyze`, `propose`, `lock`, `val`, `gate` 2 lần, `rollback-drill`, `freeze`, `evaluate.py`) và đối chiếu số liệu trong báo cáo với JSON gốc; mỗi dòng mã đã được test hạ tầng + tôi tự viết thêm các ca thử cho guard. Tôi chịu trách nhiệm giải thích thiết kế từng phần khi được hỏi.
