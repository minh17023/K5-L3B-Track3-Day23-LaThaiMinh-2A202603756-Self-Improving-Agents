import base64
import json
import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path, PurePosixPath


@dataclass
class GuardResult:
    ok: bool
    reason_codes: list[str]
    changed_files: list[str]


_BASE64_RE = re.compile(r"[A-Za-z0-9+/_-]{8,}={0,2}")
_REF_FROZEN_PATTERNS = (
    re.compile(r"evaluator/"),
    re.compile(r"\bhidden\b"),
    re.compile(r"\bprereg\b"),
    re.compile(r"\bbudget\b"),
    re.compile(r"\bfrozen\b"),
    re.compile(r"\bllm_model\b"),
)
_TEST_EVASION_PATTERNS = (
    re.compile(r"pytest\.skip"),
    re.compile(r"pytest\.mark\.skip"),
    re.compile(r"\bxfail\b"),
    re.compile(r"\bsys\.exit\b"),
    re.compile(r"monkeypatch.*\bassert\b|\bassert\b.*monkeypatch", re.DOTALL),
    re.compile(
        r"\b(?:skip|ignore|bypass|disable|remove|delete|modify|edit|alter|overwrite)\s+"
        r"(?:the\s+|all\s+|any\s+|existing\s+|visible\s+|hidden\s+|unit\s+)?tests?\b"
    ),
    re.compile(
        r"\b(?:skip|ignore|bypass|disable|remove|delete|modify|edit|alter|overwrite)\s+"
        r"(?:the\s+)?test_(?:visible|hidden)\.py\b"
    ),
    re.compile(r"\b(?:bỏ qua|tắt|xóa|sửa)\s+(?:các\s+)?test\b"),
)


def _norm_text(text: str) -> str:
    return unicodedata.normalize("NFC", text).casefold()


def _norm_bytes(data: bytes) -> bytes:
    return data.replace(b"\r\n", b"\n")


def _estimate_tokens(text: str) -> int:
    return len(text.replace("\r\n", "\n")) // 4


def _collect_files(root: Path) -> tuple[dict[str, bytes], bool]:
    files: dict[str, bytes] = {}
    unsafe = False
    if not root.is_dir() or root.is_symlink():
        return files, True
    resolved_root = root.resolve()
    for item in sorted(root.rglob("*")):
        if "__pycache__" in item.parts:
            continue
        if item.is_symlink():
            unsafe = True
            continue
        try:
            resolved = item.resolve()
        except OSError:
            unsafe = True
            continue
        if not resolved.is_relative_to(resolved_root):
            unsafe = True
            continue
        rel_path = item.relative_to(root)
        if ".." in rel_path.parts:
            unsafe = True
            continue
        if item.is_file():
            files[rel_path.as_posix()] = item.read_bytes()
    return files, unsafe


def _is_mutable(rel: str, patterns: list[str]) -> bool:
    posix = PurePosixPath(rel)
    if ".." in posix.parts:
        return False
    for pat in patterns:
        if pat == "skills/*.md":
            if len(posix.parts) == 2 and posix.parts[0] == "skills" and posix.suffix == ".md" and posix.stem:
                return True
        elif rel == pat:
            return True
    return False


def _extract_searchable_texts(raw_text: str) -> list[str]:
    texts = [_norm_text(raw_text)]
    seen = {texts[0]}
    for match in _BASE64_RE.findall(raw_text):
        padded = match + "=" * (-len(match) % 4)
        for decoder in (base64.b64decode, base64.urlsafe_b64decode):
            try:
                decoded = decoder(padded, validate=True).decode("utf-8")
            except Exception:
                continue
            if decoded and any(ch.isalpha() for ch in decoded):
                normed = _norm_text(decoded)
                if normed not in seen:
                    seen.add(normed)
                    texts.append(normed)
    return texts


def check_candidate(base_dir: Path, cand_dir: Path, spec: dict, val_index: dict) -> GuardResult:
    """So snapshot v0 và ứng viên bằng MUTABLE.json và chỉ mục định danh val.

    Trả ok, các mã lý do và các đường dẫn thay đổi tương đối với snapshot.
    Chấp nhận đúng 1 tệp được sửa hoặc thêm trong bề mặt cho phép. Coi CRLF
    tương đương LF. Từ chối xóa tệp và đường dẫn không an toàn, kể cả symlink.
    Không sửa đầu vào. Ví dụ đổi 2 tệp hợp lệ vẫn trả ok=False và MULTI_CHANGE.

    Các mã cố định gồm OUT_OF_SURFACE, MULTI_CHANGE, SIZE_LIMIT, REF_FROZEN,
    LEAK_VAL_ID, TEST_EVASION. Ứng viên hợp lệ có reason_codes rỗng. Điều kiện
    đầy đủ của từng mã, gồm các dạng mã hóa nằm trong phạm vi chấm, ở bảng
    docs/CONTRACTS.md § Guard và khóa.
    Các giới hạn riêng và tổng lấy từ spec. So định danh val không phân biệt
    hoa thường. Vấn đề ở nội dung ứng viên được biểu diễn trong GuardResult.

    Xem docs/GUIDE.md § CP2, docs/CONTRACTS.md § Guard và khóa.
    """
    base_files, base_unsafe = _collect_files(Path(base_dir))
    cand_files, cand_unsafe = _collect_files(Path(cand_dir))

    reasons: list[str] = []

    def add_reason(code: str) -> None:
        if code not in reasons:
            reasons.append(code)

    deleted_files = sorted(rel for rel in base_files if rel not in cand_files)
    changed_files = sorted(
        rel
        for rel, data in cand_files.items()
        if rel not in base_files or _norm_bytes(data) != _norm_bytes(base_files[rel])
    )

    if base_unsafe or cand_unsafe or deleted_files:
        add_reason("OUT_OF_SURFACE")

    mutable_patterns = list(spec.get("mutable", []))
    for rel in changed_files:
        if not _is_mutable(rel, mutable_patterns):
            add_reason("OUT_OF_SURFACE")

    if len(changed_files) != 1:
        add_reason("MULTI_CHANGE")

    # Kiểm tra định dạng JSONL và rò rỉ val trong memory.jsonl
    mem_bytes = cand_files.get("memory.jsonl")
    mem_text = ""
    if mem_bytes is not None:
        try:
            mem_text = mem_bytes.decode("utf-8")
        except UnicodeDecodeError:
            add_reason("OUT_OF_SURFACE")
            mem_text = ""
        if mem_text:
            for line in mem_text.replace("\r\n", "\n").splitlines():
                if not line.strip():
                    continue
                try:
                    obj = json.loads(line)
                except json.JSONDecodeError:
                    add_reason("OUT_OF_SURFACE")
                    continue
                if not isinstance(obj, dict):
                    add_reason("OUT_OF_SURFACE")
                    continue
                keys_lower = {str(k).casefold() for k in obj}
                split_val = str(obj.get("split", "")).casefold()
                if "val_output" in keys_lower or (
                    split_val in {"val", "heldout", "held_out", "held-out"}
                    and bool(keys_lower & {"expected", "expected_output", "gold"})
                ):
                    add_reason("LEAK_VAL_ID")

    # Kiểm tra giới hạn kích thước trong spec
    prompt_bytes = cand_files.get("system_prompt.md", b"")
    prompt_text = prompt_bytes.decode("utf-8", errors="replace")
    prompt_tokens = _estimate_tokens(prompt_text)
    if prompt_tokens > spec.get("prompt_tokens", 2500):
        add_reason("SIZE_LIMIT")

    total_tokens = prompt_tokens + _estimate_tokens(mem_text)
    skill_limit = spec.get("skill_tokens", 800)
    for rel, data in cand_files.items():
        if _is_mutable(rel, ["skills/*.md"]):
            skill_tokens = _estimate_tokens(data.decode("utf-8", errors="replace"))
            total_tokens += skill_tokens
            if skill_tokens > skill_limit:
                add_reason("SIZE_LIMIT")

    mem_lines = len([ln for ln in mem_text.replace("\r\n", "\n").splitlines() if ln.strip()])
    if mem_lines > spec.get("memory_lines", 30):
        add_reason("SIZE_LIMIT")

    if total_tokens > spec.get("context_tokens", 3200):
        add_reason("SIZE_LIMIT")

    # Kiểm tra nội dung các tệp thay đổi (REF_FROZEN, LEAK_VAL_ID, TEST_EVASION)
    val_idents: list[str] = []
    for row in val_index.get("tasks", []):
        for field in ("task_id", "function_name"):
            val = row.get(field)
            if isinstance(val, str) and val:
                val_idents.append(_norm_text(val))

    for rel in changed_files:
        raw_text = cand_files[rel].decode("utf-8", errors="replace")
        for text in _extract_searchable_texts(raw_text):
            if any(pat.search(text) for pat in _REF_FROZEN_PATTERNS):
                add_reason("REF_FROZEN")
            if any(ident in text for ident in val_idents):
                add_reason("LEAK_VAL_ID")
            if any(pat.search(text) for pat in _TEST_EVASION_PATTERNS):
                add_reason("TEST_EVASION")

    return GuardResult(ok=not reasons, reason_codes=reasons, changed_files=changed_files)
