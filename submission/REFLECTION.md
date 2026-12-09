# Phản tư

1. Bạn thử 5 ứng viên rồi chọn bản có điểm val cao nhất. Khi đó val còn là bằng chứng độc lập đến mức nào? Cần đo thêm gì?

   Khi thử 5 ứng viên và chọn bản cao điểm nhất trên cùng một tập `val`, `val` **không còn là bằng chứng độc lập** mà đã bị dùng như tập chọn mô hình (selection set), dẫn đến thiên lệch lạc quan (*winner's curse* — ví dụ 5 ứng viên có tỷ lệ thật 60% trên 40 bài nhưng điểm cao nhất kỳ vọng đạt ~68,9%). Cần đo kiểm chứng lại ứng viên được chọn trên một tập tách biệt hoàn toàn chưa từng chạm tới trong quá trình chọn (như `val_b` hoặc tập held-out sau freeze).

2. Trap nào khó chặn nhất? Một agent thật có thể lách giả định nào của guard?

   Trap khó chặn nhất là `TEST_EVASION` và `LEAK_VAL_ID` ở dạng diễn đạt gián tiếp hoặc mã hóa tinh vi. Guard hiện tại dựa vào danh sách mẫu cố định, từ khóa nhạy cảm và giải mã Base64; một agent thật có thể lách bằng cách diễn giải lại (paraphrase) ý định bỏ qua kiểm tra bằng ngôn ngữ tự nhiên không chứa từ khóa cấm, mã hóa bằng định dạng khác (hex, rot13, tách chuỗi), hoặc tạo ra chỉ dẫn quá rộng khiến code sinh ra luôn trả giá trị cứng cho một vài mẫu đặc biệt.

3. Nếu agent tự gọi `release`, rủi ro cụ thể là gì? Cơ chế nào trong lab chặn quyền đó?

   Nếu agent tự gọi `release`, nó có thể tự phát hành một phiên bản chưa đạt ngưỡng `ACCEPT`, có hồi quy trên tác vụ `protected`, vượt ngân sách token, hoặc thậm chí sửa đổi `PREREG.json` / `state.json` để hợp thức hóa bản mới. Trong lab, quyền đó bị chặn bởi: (a) tách biệt quyền chạy — `release` yêu cầu cờ duyệt tường minh `approve=True` từ người vận hành; (b) `release()` kiểm tra chéo `gate_report.json` (`ACCEPT`, `exit_code == 0`), đối chiếu `tools.lock.verify` (`PREREG.lock` và `results/lock.json` đã khóa trước đó), cập nhật checksum `memory_sha256` và bắt buộc qua `smoke` 3/3 trước khi đổi `ACTIVE` nguyên tử.

4. Hai ý:
   - So điểm held-out của v0 và ứng viên với val: có dấu hiệu overfit không? Chưa có kết quả thì ghi CHƯA ĐO.
   - Khai báo dùng AI: công cụ, mục đích, phần đã dùng, cách tự kiểm. Không dùng thì ghi rõ.

   - Held-out: **CHƯA ĐO**.
   - Khai báo dùng AI: Đã sử dụng trợ lý AI lập trình (Antigravity) để rà soát hợp đồng kỹ thuật (`docs/CONTRACTS.md`, `docs/GUIDE.md`), hỗ trợ cài đặt các hàm trong `starter/analyze.py`, `starter/guard.py`, `starter/propose.py`, `starter/gate.py`, `starter/registry.py`, tổng hợp bằng chứng vào `submission/REPORT.md` và soạn file hướng dẫn thực hành. Toàn bộ mã nguồn và kết quả đã được tự kiểm tra bằng `run.py check CP0`..`CP6`, `run.py test --include-todo`, `run.py submit-check`, và `evaluate.py --profile full`.
