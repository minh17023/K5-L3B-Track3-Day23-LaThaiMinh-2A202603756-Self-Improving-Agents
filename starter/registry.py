import shutil
import tempfile
from pathlib import Path

from harness.contracts import atomic_text, file_hash, read_json, tree_hash, write_json

# Giữ nguyên tên smoke ở mức module: test thay hàm này bằng bản giả.
# Cho sẵn thêm: harness.registry_ops.snapshot(registry_dir, version) kiểm schema
# state, checksum memory và manifest <version>.sha256.json; harness.contracts có
# file_hash, tree_hash, write_json, atomic_text; tools.lock có verify.
from harness.registry_ops import ReleaseBlocked, smoke, smoke_label, snapshot
from tools import lock as lock_tools


def release(version: str, gate_report: Path, lock: Path, approve: bool) -> dict:
    """Nhận phiên bản v1, đường dẫn biên bản gate, lock và phê duyệt tường minh.

    lock là <workspace>/results/lock.json, vì vậy workspace = lock.parent.parent
    và registry = workspace/"versions". Trình tự:

    1. Chặn khi approve khác True hoặc version khác "v1".
    2. tools.lock.verify(workspace, lock) xác minh ứng viên và PREREG còn khớp.
    3. Biên bản gate phải ACCEPT, exit_code 0, lock_hash bằng file_hash(lock),
       cand_hash và prereg_hash khớp lock.
    4. Chép candidates/<tên trong lock> sang thư mục tạm, ghi lại
       state.json.memory_sha256 = file_hash(memory.jsonl).
    5. smoke(thư mục tạm, workspace) trả {"passed": 3, "total": 3} mới đi tiếp.
    6. Tạo versions/v1 (đã có mà tree_hash khác thì chặn), ghi
       versions/v1.sha256.json = {"snapshot_hash": ...}, rồi atomic_text ACTIVE.

    Trả {"active": "v1", "smoke": "3/3", "snapshot_hash": ...}; smoke là chuỗi
    do smoke_label tạo. Mọi điều kiện không đạt ném ReleaseBlocked và giữ
    ACTIVE. Ví dụ smoke 2/3 chặn phát hành v1.

    Xem docs/GUIDE.md § CP5, docs/CONTRACTS.md § Registry.
    """
    if approve is not True or version != "v1":
        raise ReleaseBlocked("Cần phê duyệt tường minh và phiên bản v1")

    lock = Path(lock)
    gate_report = Path(gate_report)
    workspace = lock.parent.parent
    registry = workspace / "versions"

    try:
        report = read_json(gate_report)
    except (OSError, ValueError) as exc:
        raise ReleaseBlocked("Không đọc được biên bản gate") from exc

    if report.get("decision") != "ACCEPT" or report.get("exit_code") != 0:
        raise ReleaseBlocked("Gate chưa ACCEPT nên chặn phát hành")

    try:
        locked = lock_tools.verify(workspace, lock)
        lock_digest = file_hash(lock)
    except (OSError, ValueError, KeyError) as exc:
        raise ReleaseBlocked(f"Xác minh lock thất bại: {exc}") from exc

    if (
        report.get("lock_hash") != lock_digest
        or report.get("cand_hash") != locked.get("cand_hash")
        or report.get("prereg_hash") != locked.get("prereg_hash")
    ):
        raise ReleaseBlocked("Biên bản gate không khớp khóa ứng viên")

    cand_src = lock_tools.candidate_path(workspace, locked["candidate"])
    with tempfile.TemporaryDirectory() as tmp_dir:
        staged = Path(tmp_dir) / "v1"
        shutil.copytree(cand_src, staged, ignore=shutil.ignore_patterns("__pycache__"))
        state_path = staged / "state.json"
        state = read_json(state_path)
        state["memory_sha256"] = file_hash(staged / "memory.jsonl")
        write_json(state_path, state)

        smoke_res = smoke(staged, workspace)
        if smoke_res.get("passed") != 3 or smoke_res.get("total") != 3:
            raise ReleaseBlocked("Smoke chưa đạt 3/3")

        snap_hash = tree_hash(staged)
        dest = registry / "v1"
        if dest.exists():
            if tree_hash(dest) != snap_hash:
                raise ReleaseBlocked("Phiên bản v1 đã tồn tại với nội dung khác")
        else:
            shutil.copytree(staged, dest)

    write_json(registry / "v1.sha256.json", {"snapshot_hash": snap_hash})
    atomic_text(registry / "ACTIVE", "v1\n")
    return {
        "active": "v1",
        "smoke": smoke_label(smoke_res),
        "snapshot_hash": snap_hash,
    }


def rollback(to: str, registry_dir: Path) -> dict:
    """Nhận phiên bản đích và thư mục registry, trả biên bản khôi phục.

    snapshot(registry_dir, to) kiểm snapshot và state trước, sau đó
    smoke(đường dẫn snapshot) phải đạt, cuối cùng mới đổi ACTIVE nguyên tử bằng
    atomic_text. registry_dir có thể là bản nháp ngoài versions/, smoke mặc
    định lấy tác vụ từ workspace của lab. Trả active, smoke (chuỗi "3/3"),
    state_restored, state_sha256 (file_hash của state.json), memory_sha256
    (giá trị trong state). Nếu ACTIVE đã đúng đích, không ghi lại con trỏ và
    trả cùng biên bản. Snapshot thiếu, lỗi schema hoặc smoke trượt gây
    ReleaseBlocked. Ví dụ v1 về v0 cho active="v0", state_restored=True.

    Xem docs/GUIDE.md § CP5, docs/CONTRACTS.md § Registry.
    """
    registry_dir = Path(registry_dir)
    snap_path, state = snapshot(registry_dir, to)
    smoke_res = smoke(snap_path)
    if smoke_res.get("passed") != 3 or smoke_res.get("total") != 3:
        raise ReleaseBlocked("Smoke khôi phục chưa đạt 3/3")

    active_file = registry_dir / "ACTIVE"
    current = active_file.read_text(encoding="utf-8").strip() if active_file.is_file() else ""
    if current != to:
        atomic_text(active_file, f"{to}\n")

    return {
        "active": to,
        "smoke": smoke_label(smoke_res),
        "state_restored": True,
        "state_sha256": file_hash(snap_path / "state.json"),
        "memory_sha256": state["memory_sha256"],
    }
