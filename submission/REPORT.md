# Báo cáo quyết định

## Điều kiện đo

| Mục | Ghi nhận |
|---|---|
| Mode và model thực dùng | Mode `mock`, model `qwen/qwen3-coder-30b-a3b-instruct`, seed `2311`, 0 USD. |
| Lý do chọn ngưỡng trước val | Giữ bộ ngưỡng chuẩn trong khoảng cho phép (`min_net_gain=4`, `max_broken=2`, `max_protected_broken=0`, `max_critical=0`, `max_token_increase_pct=20`, `require_significance=false`, `alpha=0.10`, `smoke_required=3`) để đảm bảo mức tăng ròng tối thiểu +10 pp trên 40 cặp, không làm hỏng bài protected hay gây lỗi hệ thống, đồng thời tránh tăng token quá 20% bằng cách nhồi context. |
| Có dùng ứng viên mẫu hoặc sửa tay không | Không (`used_example: false`, `edited_by_human: false`). Ứng viên `v1` được tạo bằng `python run.py propose` từ `submission/idea.json`. |

## Bảng từ bằng chứng

Chạy `python run.py report-tables` để sinh bảng sau. Không sửa tay.

<!-- tables:auto -->
| Chỉ số | Kết quả |
|---|---|
| Ứng viên | v1 |
| Tệp thay đổi | system_prompt.md |
| SHA-256 cấu hình v0 | 964ede15b100d6215f1234a16d2165c93deacaf6119de153417ed8f2e63e973c |
| SHA-256 cấu hình ứng viên | 3f616865bf628040f90b600a41565a00a21613ba724c28ee85b6542a54a6ddcc |
| Cụm dev | chunk:edge_empty (3), dedupe:edge_order (3), moving_average:edge_window (3) |
| Dự đoán Δpass | 15.0 pp |
| Dự đoán Δtoken | 8.0 % |
| Cùng đạt / cải thiện b / hồi quy c / cùng trượt | 17 / 8 / 3 / 12 |
| Hồi quy protected | 2 |
| Δpass | 12,50 pp |
| McNemar exact p | 0,2266 |
| Khoảng tin cậy 90 % | 0,00 đến 25,00 pp |
| Δtoken | 9,97 % |
| Quyết định | REJECT |
| Rollback | v0, smoke 3/3 |
<!-- /tables:auto -->

## Lập luận

| Mục | Phân tích |
|---|---|
| Mỗi câu thêm vào dựa trên bằng chứng dev nào (task_id, bạn thấy gì) | Câu 1 (*For chunking, keep the final partial batch and reject empty input or nonpositive size.*): dựa trên `dev-chunk-50ce085b3a`, `dev-chunk-5a0b7d48d0`, `dev-chunk-f227677edf` (v0 qua `visible` nhưng trượt `evaluator` với tag `edge_empty` vì `issue.md` yêu cầu giữ batch cuối và từ chối input rỗng / size <= 0). Câu 2 (*For moving average, reject nonpositive window, empty input, or window larger than input length.*): dựa trên `dev-moving-average-67f4d2b7bd`, `dev-moving-average-e03ee8f35c`, `dev-moving-average-fb26dc304b` (trượt `evaluator` với tag `edge_window`). |
| Quyết định là gì, mỗi lý do ứng với ngưỡng nào | Quyết định: **REJECT** (exit code 1). Mặc dù tăng ròng `b - c = 8 - 3 = 5 >= 4` (`min_net_gain=4`), `critical = 0 <= 0` (`max_critical=0`) và `Δtoken = +9,97% <= 20%` (`max_token_increase_pct=20`), ứng viên vi phạm 2 ngưỡng: (1) `c = 3 > 2` (`max_broken=2`) và (2) `c_protected = 2 > 0` (`max_protected_broken=0`). |
| Δpass và Δtoken: dự đoán so với đo thật | Dự đoán Δpass là `+15.0 pp`, đo thật là `+12,50 pp` (lệch `-2,50 pp`, do có 3 bài bị hồi quy ngoài dự kiến). Dự đoán Δtoken là `+8.0%`, đo thật là `+9,97%` (lệch `+1,97%`, nằm gọn trong trần 20%). |
| Bài nào đổi đạt/trượt, thuộc nhóm lỗi nào. Nêu ít nhất một bài bị làm hỏng (c), nếu không có ghi c = 0 | Tổng 11 flips: **8 cải thiện (`b`)**: `val-chunk-3877a78313`, `val-chunk-89d0ae5397` (protected), `val-chunk-aca6163b3d` (`chunk`); `val-merge-config-ab1d9cd77f` (`merge_config`); `val-normalize-name-9e8f1ddaab` (`normalize_name`); `val-paginate-2f5a39369a` (`paginate`); `val-parse-ts-8ddd7cdd5c` (`parse_ts`); `val-round-money-a9c0827bec` (`round_money`). **3 bài bị làm hỏng (`c`)**: `val-merge-config-47b56aaf6e` (`merge_config`, **protected**), `val-paginate-0e8af1df35` (`paginate`, **protected**), `val-round-money-07efdb38e6` (`round_money`, không protected). |
| Val còn hạn chế gì (ít mẫu, thiên lệch khi chọn ứng viên) | Tập `val` chỉ có `n = 40` cặp nên phương sai lớn (CI 90% rộng `[0,00; 25,00] pp`, McNemar exact `p = 0,2266`), dễ bị hiệu ứng *winner's curse* (thiên lệch lạc quan) nếu thử nhiều ứng viên rồi chọn bản cao điểm nhất trên cùng một tập `val`. Ngoài ra chạy ở mode `mock` chỉ phản ánh bộ quy tắc giả lập chứ chưa phản ánh độ dao động thực của LLM. |
| Held-out so với val, chưa có thì ghi CHƯA ĐO | **CHƯA ĐO** (giảng viên đo sau freeze trên `v0` và `v1`). |
| Bước tiếp theo và cách kiểm chứng | Giữ `ACTIVE = v0`. Trên một workspace mới sau mốc CP2, thu hẹp bài học chỉ tập trung vào một họ lỗi cụ thể hoặc tách thành skill riêng theo `family` (tránh gợi ý quá rộng gây hồi quy chéo sang `merge_config`, `paginate`, `round_money`), sau đó khóa ứng viên mới, chạy paired `val` và kiểm chứng trên tập độc lập như `val_b`. |
