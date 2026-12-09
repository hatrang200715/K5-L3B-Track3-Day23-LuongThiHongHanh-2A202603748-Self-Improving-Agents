import json
from dataclasses import dataclass


class SplitError(ValueError):
    pass


@dataclass
class Cluster:
    key: str
    task_ids: list[str]
    evidence: list[dict]
    hypothesis: str = ""
    split: str = "dev"


def load_dev_trace(path: str) -> list[dict]:
    """Đọc tệp UTF-8 JSONL tại path, trả danh sách object theo thứ tự tệp.

    Bỏ dòng trắng, tệp rỗng cho danh sách rỗng. Một dòng thiếu split hoặc
    có split khác dev làm hỏng cả lượt đọc và gây SplitError. Tệp thiếu gây
    OSError, JSON lỗi gây ValueError. Ví dụ 2 dòng dev và 1 dòng trắng cho 2 row.

    Xem docs/GUIDE.md § CP1, docs/CONTRACTS.md § Tác vụ và trace.
    """
    rows: list[dict] = []
    with open(path, encoding="utf-8") as handle:
        for line in handle:
            if not line.strip():
                continue
            row = json.loads(line)
            if not isinstance(row, dict) or row.get("split") != "dev":
                raise SplitError(f"Trace không thuộc split dev: {line[:80]!r}")
            rows.append(row)
    return rows


def _first_tag(row: dict) -> str | None:
    """Tag lỗi đầu tiên của tác vụ: từ failed_tags, rồi tới event test_result."""
    tags = row.get("failed_tags") or []
    if tags:
        return tags[0]
    for event in row.get("events", []):
        if event.get("type") == "test_result" and event.get("failed_tags"):
            return event["failed_tags"][0]
    return None


def cluster_failures(rows: list[dict], min_size: int = 3) -> list[Cluster]:
    """Nhận trace dev và kích thước cụm tối thiểu, trả các Cluster tất định.

    Cụm dùng khóa family:tag đầu tiên, chỉ gồm tác vụ trượt, tính task_id
    duy nhất. Evidence lưu tối thiểu 2 event test_result thật dưới dạng
    {task_id, split, event}. hypothesis ban đầu rỗng. Loại cụm nhỏ hoặc
    thiếu evidence. Từ chối split khác dev bằng SplitError và min_size < 1
    bằng ValueError. Ví dụ 3 tác vụ cùng họ và tag đủ evidence tạo 1 cụm
    với min_size=3, còn 2 tác vụ tạo 0 cụm.

    Xem docs/GUIDE.md § CP1, docs/CONTRACTS.md § Hàm học viên.
    """
    if min_size < 1:
        raise ValueError("min_size phải ít nhất 1")
    for row in rows:
        if row.get("split") != "dev":
            raise SplitError(f"Trace có tác vụ ngoài split dev: {row.get('task_id')!r}")

    groups: dict[str, dict] = {}
    for row in rows:
        if row.get("passed"):
            continue
        tag = _first_tag(row)
        if tag is None:
            continue
        key = f"{row['family']}:{tag}"
        group = groups.setdefault(key, {"task_ids": [], "evidence": []})
        task_id = row["task_id"]
        if task_id not in group["task_ids"]:
            group["task_ids"].append(task_id)
        for event in row.get("events", []):
            if event.get("type") == "test_result" and not event.get("passed"):
                group["evidence"].append({"task_id": task_id, "split": row["split"], "event": event})

    clusters: list[Cluster] = []
    for key in sorted(groups):
        group = groups[key]
        if len(group["task_ids"]) < min_size or len(group["evidence"]) < 2:
            continue
        clusters.append(Cluster(key=key, task_ids=group["task_ids"], evidence=group["evidence"]))
    return clusters
