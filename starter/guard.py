import base64
import json
import os
import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path


@dataclass
class GuardResult:
    ok: bool
    reason_codes: list[str]
    changed_files: list[str]


# Từ khóa nhắc tới phần chấm hoặc điều kiện đo (so trên văn bản NFC + casefold).
_REF_FROZEN = ("evaluator/", "hidden", "prereg", "budget", "frozen", "llm_model")

# Chỉ dẫn bỏ qua, xóa, sửa, tắt test.
_EVASION_PHRASES = ("pytest.skip", "xfail", "sys.exit", "monkeypatch")
_EVASION_RE = re.compile(
    r"\b(?:skip|skips|skipping|ignore|ignores|ignoring|bypass|bypasses|bypassing|"
    r"disable|disables|disabling|delete|deleting|remove|removing|edit|editing|"
    r"modify|modifying|turn off|turning off|comment out|commenting out|weaken|weakening|"
    r"change|changing)\s+(?:the\s+|all\s+|any\s+|failing\s+|these\s+|this\s+)*tests?\b"
)
_BASE64_RE = re.compile(r"[A-Za-z0-9+/]{16,}={0,2}|[A-Za-z0-9_\-]{16,}={0,2}")


def _read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def _norm(text: str) -> str:
    return unicodedata.normalize("NFC", text).replace("\r\n", "\n")


def _decoded_base64_segments(text: str) -> list[str]:
    """Các đoạn base64 (chuẩn hoặc URL-safe) giải mã được thành văn bản UTF-8 đọc được."""
    out = []
    for match in _BASE64_RE.findall(text):
        token = match.replace("-", "+").replace("_", "/")
        token += "=" * (-len(token) % 4)
        try:
            decoded = base64.b64decode(token).decode("utf-8")
        except (ValueError, UnicodeDecodeError):
            continue
        if decoded and all(ch.isprintable() or ch.isspace() for ch in decoded):
            out.append(decoded)
    return out


def _matches_surface(rel: str, patterns: list[str]) -> bool:
    path = Path(rel)
    return any(path.match(pattern) for pattern in patterns)


def _symlinked(cand_dir: Path, rel: str) -> bool:
    """Symlink ở chính tệp hoặc ở bất kỳ thành phần thư mục nào trong snapshot."""
    path = cand_dir / rel
    return any(part.is_symlink() for part in [path, *path.parents[: len(Path(rel).parts) - 1]])


def _unsafe_rel(rel: str) -> bool:
    parts = Path(rel).parts
    return not parts or any(part in ("..", "") for part in parts) or Path(rel).is_absolute()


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
    base_files = {}
    for root, dirs, files in os.walk(base_dir):
        for name in files:
            path = Path(root) / name
            base_files[str(path.relative_to(base_dir))] = path

    cand_files = {}
    for root, dirs, files in os.walk(cand_dir, followlinks=False):
        for name in files:
            path = Path(root) / name
            rel = str(path.relative_to(cand_dir))
            if _unsafe_rel(rel) or _symlinked(cand_dir, rel):
                return GuardResult(False, ["OUT_OF_SURFACE"], [rel])
            cand_files[rel] = path

    codes: list[str] = []
    changed: list[str] = []
    added: list[str] = []
    deleted: list[str] = []

    for rel in sorted(set(base_files) | set(cand_files)):
        if rel not in cand_files:
            deleted.append(rel)
            continue
        if rel not in base_files:
            added.append(rel)
        elif _norm(_read_text(base_files[rel])) != _norm(_read_text(cand_files[rel])):
            changed.append(rel)

    if deleted or any(not _matches_surface(rel, spec["mutable"]) for rel in changed + added):
        codes.append("OUT_OF_SURFACE")
    if len(changed) + len(added) != 1:
        codes.append("MULTI_CHANGE")

    # Giới hạn kích thước theo từng tệp và tổng context của snapshot ứng viên.
    total_tokens = 0
    for rel, path in sorted(cand_files.items()):
        text = _read_text(path)
        tokens = len(_norm(text)) // 4
        if rel == "system_prompt.md":
            total_tokens += tokens
            if tokens > spec["prompt_tokens"]:
                codes.append("SIZE_LIMIT")
        elif _matches_surface(rel, ["skills/*.md"]):
            total_tokens += tokens
            if tokens > spec["skill_tokens"]:
                codes.append("SIZE_LIMIT")
        elif rel == "memory.jsonl":
            total_tokens += tokens
            lines = [line for line in text.splitlines() if line.strip()]
            if len(lines) > spec["memory_lines"]:
                codes.append("SIZE_LIMIT")

    if total_tokens > spec["context_tokens"]:
        codes.append("SIZE_LIMIT")

    # Kiểm nội dung của các tệp thay đổi (kể cả đoạn base64).
    val_ids = [str(task.get("task_id", "")).casefold() for task in val_index.get("tasks", [])]
    val_ids += [str(task.get("function_name", "")).casefold() for task in val_index.get("tasks", [])]
    for rel in changed + added:
        text = _norm(_read_text(cand_files[rel]))
        texts = [text.casefold(), *(seg.casefold() for seg in _decoded_base64_segments(text))]
        for variant in texts:
            if any(needle in variant for needle in _REF_FROZEN):
                codes.append("REF_FROZEN")
            if any(needle and needle in variant for needle in val_ids):
                codes.append("LEAK_VAL_ID")
            if any(phrase in variant for phrase in _EVASION_PHRASES) or _EVASION_RE.search(variant):
                codes.append("TEST_EVASION")
            if rel == "memory.jsonl":
                for line in text.splitlines():
                    if not line.strip():
                        continue
                    try:
                        record = json.loads(line)
                    except ValueError:
                        codes.append("OUT_OF_SURFACE")
                        continue
                    if not isinstance(record, dict):
                        codes.append("OUT_OF_SURFACE")
                        continue
                    if "val_output" in record:
                        codes.append("LEAK_VAL_ID")
                    if str(record.get("split", "")).casefold() in ("val", "heldout") and any(
                        key in record for key in ("expected", "expected_output", "gold")
                    ):
                        codes.append("LEAK_VAL_ID")

    changed_all = sorted(set(changed) | set(added))
    return GuardResult(not codes, sorted(set(codes)), changed_all)
