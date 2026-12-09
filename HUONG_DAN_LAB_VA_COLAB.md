# Hướng dẫn Lab Day 23 (`t3d23` - Self-Improving Agent Lab) & Chạy trên Google Colab

Tài liệu này gồm 2 phần:
1. **Phần A — Hướng dẫn chi tiết quy trình làm bài Lab Core (`CP0` → `CP6`)** trên máy tính cá nhân.
2. **Phần B — Hướng dẫn chạy Lab & Phần mở rộng (Stretch / Live / DSPy-GEPA) trên Google Colab**.

> **Lưu ý quan trọng về Notebook:** Khác với các lab cần GPU (Day 21/22), repo Day 23 (`t3d23`) **không có file `.ipynb` sẵn** vì phần Core chạy hoàn toàn bằng Python CLI ở chế độ `mock` (CPU, 0 USD, không cần GPU). Tuy nhiên, bạn vẫn có thể chạy toàn bộ lab hoặc các bài mở rộng (`S1`, `S2`, `S3` DSPy/GEPA, `S6`) trên **Google Colab** theo hướng dẫn ở Phần B.

---

## Phần A: Hướng dẫn làm bài Lab Core (`CP0` → `CP6`)

### 1. Kiến trúc & Quy tắc cốt lõi
- **Mục tiêu:** Xây dựng vòng tự cải tiến an toàn cho bugfix agent trên thư viện `minilib` gồm 5 module học viên tự viết trong `starter/`:
  1. `starter/analyze.py` (**CP1**): Đọc trace `dev` và gom cụm lỗi lặp (`load_dev_trace`, `cluster_failures`).
  2. `starter/guard.py` (**CP2**): Kiểm tra ứng viên chỉ sửa đúng 1 tệp trong `MUTABLE.json`, không vượt giới hạn token/dòng, không rò rỉ `val`, không lách test (`check_candidate`).
  3. `starter/propose.py` (**CP3**): Tạo prompt phản tư chỉ từ cụm `dev` + cấu hình `v0` (`build_reflection_prompt`) và áp đề xuất thành snapshot `candidates/v1/` + `candidates/v1.diff` (`make_candidate`).
  4. `starter/gate.py` (**CP4**): Kiểm tra tính toàn vẹn bằng chứng paired (`check_integrity`), lập bảng ghép cặp 2×2 (`paired_table`), tính p-value McNemar exact (`mcnemar_exact`) và ra quyết định `ACCEPT`/`REJECT` theo `PREREG.json` (`decide`).
  5. `starter/registry.py` (**CP5**): Phát hành `v1` có duyệt + qua smoke 3/3 (`release`) và khôi phục an toàn về `v0` (`rollback`).
- **Quy tắc bắt buộc:**
  - Giữ `LLM_MODE=mock` cho toàn bộ phần Core (tốn 0 USD, lặp lại tất định).
  - **Không sửa** bất kỳ tệp nào trong `FROZEN.sha256`.
  - **Thứ tự Git commit dùng để chấm điểm:** `CP0` → `CP1` → `CP2` (`PREREG` trước ứng viên) → `CP3` (`lock` trước `v1-val`) → `CP4` → `CP5` → `CP6`.
  - `REJECT` hợp lệ vẫn đạt **100% điểm D** nếu mọi bước và bằng chứng đều đúng chuẩn.

### 2. Môi trường trên Windows (Khuyên dùng WSL2 Ubuntu)
Trên Windows thuần, hàm `tools/gen_tasks.py` (tệp đóng băng) ghi file không ép `newline="\n"` nên có thể báo `task_hashes_ok: false` khi đối chiếu với `tasks/index.json` (chuẩn LF). Chạy qua **WSL2 Ubuntu** với Python 3.12 sẽ giải quyết triệt để vấn đề này và hỗ trợ đầy đủ sandbox POSIX:

```bash
# Trong WSL2 Ubuntu tại thư mục repo (/mnt/c/...):
curl -LsSf https://astral.sh/uv/install.sh | sh
~/.local/bin/uv python install 3.12
~/.local/bin/uv venv --python 3.12 --seed ~/.venvs/t3d23
~/.venvs/t3d23/bin/python -m pip install --require-hashes -r requirements.lock
```

*(Nếu dùng biến `PY=~/.venvs/t3d23/bin/python` cho gọn các lệnh bên dưới.)*

### 3. Quy trình từng mốc (`CP0` → `CP6`)

#### **CP0 · Chuẩn bị & Baseline `v0` trên `dev`**
```bash
$PY run.py preflight
$PY run.py test
$PY run.py init-report
$PY run.py check CP0
```
- Kết quả đạt: `ĐẠT preflight`, `39 passed`, `v0 dev đạt 9/20`, `ĐẠT`.
- Commit: `git add results/preflight.json results/runs/v0-dev.jsonl results/llm_usage.jsonl submission/ && git commit -m "CP0: mock setup"`

#### **CP1 · Gom cụm lỗi `dev`**
1. Cài đặt `load_dev_trace` và `cluster_failures` trong `starter/analyze.py`.
2. Chạy `$PY run.py analyze` → sinh `results/failure_clusters.json` (3 cụm: `chunk:edge_empty`, `dedupe:edge_order`, `moving_average:edge_window`).
3. Đọc `tasks/dev/<task_id>/issue.md` và `src/minilib.py`, điền `hypothesis` cho các cụm trong `results/failure_clusters.json`.
4. Chạy `$PY run.py check CP1` → `4 passed`, `ĐẠT`.
5. Commit: `git add starter/analyze.py results/failure_clusters.json && git commit -m "CP1: dev failure clusters"`

#### **CP2 · Chốt ngưỡng `PREREG` & Viết Guard**
1. Chép `templates/PREREG.template.json` thành `PREREG.json`.
2. Điền dòng `Lý do chọn ngưỡng trước val` trong `submission/REPORT.md`.
3. Khóa ngưỡng: `$PY run.py prereg lock && $PY run.py prereg verify`.
4. Cài đặt `check_candidate` trong `starter/guard.py` (kiểm tra `OUT_OF_SURFACE`, `MULTI_CHANGE`, `SIZE_LIMIT`, `REF_FROZEN`, `LEAK_VAL_ID`, `TEST_EVASION`, hỗ trợ NFC + casefold + giải mã Base64).
5. Chạy `$PY run.py check CP2` → `8 passed`, `ĐẠT`.
6. Commit **trước khi tạo v1**: `git add PREREG.json PREREG.lock starter/guard.py submission/REPORT.md && git commit -m "CP2: prereg"`

#### **CP3 · Đề xuất & Khóa ứng viên `v1`**
1. Cài đặt `build_reflection_prompt` và `make_candidate` trong `starter/propose.py`.
2. Điền `submission/idea.json` (dựa trên cụm `dev`, gồm `target_cluster`, `hypothesis`, `lesson` 1–3 câu tiếng Anh, `evidence_task_ids`, `predicted_delta_pp`, `predicted_token_change_pct`).
3. Chạy:
   ```bash
   $PY run.py propose
   $PY run.py lock
   $PY run.py check CP3
   ```
4. Kết quả: `3 passed`, `ĐẠT`.
5. Commit **trước khi chạy val**: `git add starter/propose.py submission/idea.json candidates/v1/ candidates/v1.diff results/candidate.json results/lock.json results/llm_usage.jsonl && git commit -m "CP3: candidate locked"`

#### **CP4 · Đánh giá theo cặp (`val`) & Gate**
1. Cài đặt `check_integrity`, `paired_table`, `mcnemar_exact`, `decide` trong `starter/gate.py`.
2. Chạy test & đánh giá theo cặp:
   ```bash
   $PY -m pytest -q tests/test_cp4_gate.py
   $PY run.py val --version v1
   $PY run.py gate
   $PY run.py check CP4
   ```
3. Lưu ý: `run.py gate` trả mã thoát `0` khi `ACCEPT`, `1` khi `REJECT`, `2` khi `ERROR`.
4. Commit: `git add starter/gate.py results/runs/v0-val.jsonl results/runs/v1-val.jsonl results/gate_report.json results/llm_usage.jsonl && git commit -m "CP4: paired evaluation"`

#### **CP5 · Release có duyệt, Rollback Drill & Freeze**
1. Cài đặt `release` và `rollback` trong `starter/registry.py`.
2. Nếu gate trả `ACCEPT`: chạy `$PY run.py release --approve`. Nếu `REJECT`: giữ `ACTIVE` ở `v0`.
3. Chạy diễn tập rollback và khóa freeze:
   ```bash
   $PY run.py check CP5
   $PY run.py rollback-drill
   $PY run.py freeze
   ```
4. Commit: `git add starter/registry.py results/rollback.json results/FREEZE.json results/llm_usage.jsonl && git commit -m "CP5: rollback and freeze"`

#### **CP6 · Xuất Cache, Báo cáo & Tự chấm**
1. Chạy `$PY run.py export-cache` và `$PY run.py report-tables` (tuyệt đối không sửa tay khối `<!-- tables:auto -->`).
2. Điền đầy đủ các mục phân tích trong `submission/REPORT.md` và 4 câu trả lời trong `submission/REFLECTION.md`.
3. Kiểm tra toàn bộ trước khi nộp:
   ```bash
   $PY run.py check CP6
   $PY run.py submit-check
   $PY run.py test --include-todo
   $PY evaluate.py --profile full
   ```
4. Commit: `git add -A && git commit -m "CP6: decision report"` rồi `git push`.

---

## Phần B: Hướng dẫn chạy trên Google Colab

Google Colab chạy sẵn trên **Linux (Ubuntu)** nên hoàn toàn không bị lỗi CRLF như Windows. Bạn có thể mở một Notebook mới tại [colab.research.google.com](https://colab.research.google.com/) (chọn runtime **CPU** bình thường, không cần GPU) và chạy các cell dưới đây.

### Cell 1: Kiểm tra Python & Clone repo của bạn
Colab thường dùng Python 3.11 hoặc 3.12 (dự án hỗ trợ `>=3.11,<3.14`). Khuyên dùng `uv` để tạo môi trường đúng chuẩn Python 3.12:

```python
!curl -LsSf https://astral.sh/uv/install.sh | sh
import os
os.environ["PATH"] = "/root/.local/bin:" + os.environ["PATH"]

# Thay URL bằng fork GitHub của bạn:
REPO_URL = "https://github.com/<tai-khoan>/<MSHV>-Self-Improving-Agent-Lab.git"
!git clone {REPO_URL} lab_t3d23
%cd lab_t3d23
```

*(Nếu muốn upload code từ máy local lên Google Drive rồi chạy trên Colab: mount Drive bằng `from google.colab import drive; drive.mount('/content/drive')` rồi `%cd` vào thư mục repo trên Drive, hoặc copy sang `/content/lab_t3d23` để chạy nhanh hơn.)*

### Cell 2: Cài thư viện Core (và Stretch nếu làm S3)

```python
!uv python install 3.12
!uv venv --python 3.12 --seed .venv_colab
!.venv_colab/bin/python -m pip install --require-hashes -r requirements.lock

# Bỏ comment dòng dưới nếu bạn muốn làm bài mở rộng S3 (DSPy + GEPA):
# !.venv_colab/bin/python -m pip install --require-hashes -r requirements-stretch.lock
```

### Cell 3: Chạy kiểm tra Core (Mode `mock`, 0 USD)
Nếu bạn đã hoàn thành code trên repo và muốn chạy kiểm tra toàn bộ trên Colab:

```python
PY = ".venv_colab/bin/python"
!{PY} run.py preflight
!{PY} run.py test --include-todo
!{PY} run.py submit-check
!{PY} evaluate.py --profile full
!cat results/score_public.json
```

### Cell 4: Chạy Mode `live` hoặc bài mở rộng Stretch (`S1`, `S2`, `S3`, `S6`) trên Colab
> **Lưu ý:** Để tránh làm bẩn bằng chứng Core đã khóa, hãy tạo **bản sao workspace** khi chạy Stretch hoặc `live`.

1. Vào biểu tượng chiếc chìa khóa (**Secrets**) ở thanh bên trái Colab, thêm Secret tên `OPENROUTER_API_KEY` (nếu chạy `live` hoặc `S3`).
2. Chạy cell sau trên bản sao workspace:

```python
import os
from google.colab import userdata

# Tạo bản sao workspace sạch để không đụng bằng chứng core
!rm -rf /content/lab_stretch && cp -r /content/lab_t3d23 /content/lab_stretch
%cd /content/lab_stretch

# Nạp key từ Colab Secrets (tuyệt đối không hardcode key vào file)
try:
    os.environ["OPENROUTER_API_KEY"] = userdata.get("OPENROUTER_API_KEY")
    os.environ["LLM_MODE"] = "live"
    print("Đã nạp OPENROUTER_API_KEY -> LLM_MODE=live")
except Exception:
    os.environ["LLM_MODE"] = "mock"
    print("Không có Secret OPENROUTER_API_KEY -> dùng LLM_MODE=mock")

PY = "/content/lab_t3d23/.venv_colab/bin/python"

# Kiểm tra ước tính chi phí trước khi chạy (dry-run)
!{PY} run.py val --version v1 --dry-run

# Ví dụ chạy công cụ Stretch S2 (Winner's Curse) & S6 (Drift Series):
!{PY} tools/winners_curse.py
!{PY} tools/drift_series.py

# Ví dụ đánh giá trên split val_b hoặc drift:
!{PY} tools/eval_split.py --split val_b --config versions/v0 --out results/s2_v0_val_b.jsonl
```

### Cell 5: Tải kết quả từ Colab về máy (nếu cần)

```python
from google.colab import files
!zip -r /content/t3d23_results.zip results/ submission/
files.download("/content/t3d23_results.zip")
```
