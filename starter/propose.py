import json
import shutil
from pathlib import Path

# Cho sẵn trong harness/proposals.py: schema Proposal, bộ đọc JSON nghiêm ngặt và
# hàm ghi diff cùng metadata. Nên đọc trước khi viết hai hàm bên dưới.
from harness.proposals import Proposal, parse_proposal, write_candidate_record


def _config_files(config_dir: Path) -> list[Path]:
    """Các tệp cấu hình của snapshot theo thứ tự ổn định, không gồm state.json."""
    files = [config_dir / "system_prompt.md", config_dir / "memory.jsonl"]
    skills = config_dir / "skills"
    if skills.is_dir():
        files += sorted(p for p in skills.glob("*.md"))
    return [p for p in files if p.is_file()]


def build_reflection_prompt(clusters: list[dict], config_dir: Path, max_cards: int = 3) -> list[dict]:
    """Nhận các cụm dev và snapshot v0, trả messages chứa role và content.

    Message cuối có content là chuỗi JSON với 3 khóa split ("dev"), cards và
    config. Card lấy từ các cụm đầu danh sách theo đúng thứ tự nhận vào, tối
    đa min(3, max_cards) và không âm. Mỗi card có key, count (len task_ids) và
    events tóm tắt từ dev (chỉ giữ suite, passed, attempt, failed_tags).
    config ánh xạ đường dẫn tương đối (system_prompt.md, skills/*.md,
    memory.jsonl) sang nội dung của snapshot. Không gửi nội dung test hoặc
    metadata riêng của evaluator. Từ chối cụm ngoài dev
    bằng ValueError. Ví dụ 5 cụm dev với max_cards=9 cho tối đa 3 card.

    Xem docs/GUIDE.md § CP3, docs/CONTRACTS.md § Proposer.
    """
    if not isinstance(max_cards, int) or max_cards < 0:
        raise ValueError("max_cards phải là số nguyên không âm")
    for cluster in clusters:
        if cluster.get("split") != "dev":
            raise ValueError(f"Cụm ngoài split dev: {cluster.get('key')!r}")

    cards = []
    for cluster in clusters[: min(3, max_cards)]:
        events = []
        for item in cluster.get("evidence", []):
            event = item.get("event", {})
            events.append({
                "suite": event.get("suite"),
                "passed": event.get("passed"),
                "attempt": event.get("attempt"),
                "failed_tags": event.get("failed_tags"),
            })
        cards.append({"key": cluster["key"], "count": len(cluster.get("task_ids", [])), "events": events})

    config = {str(path.relative_to(config_dir)): path.read_text(encoding="utf-8")
              for path in _config_files(config_dir)}
    payload = json.dumps({"split": "dev", "cards": cards, "config": config}, ensure_ascii=False)
    return [
        {"role": "system",
         "content": "You improve a bugfix agent from recurring dev failures. "
                    "Propose exactly one minimal configuration change."},
        {"role": "user", "content": payload},
    ]


def make_candidate(proposal: Proposal, base_dir: Path, out_dir: Path) -> Path:
    """Áp Proposal lên bản sao snapshot base_dir và trả đường dẫn out_dir.

    Tạo đúng 1 thay đổi cấu hình, rồi gọi write_candidate_record(out_dir,
    proposal, before, after) với nội dung trước và sau của target_file để ghi
    diff cạnh out_dir và results/candidate.json. edit_prompt và add_skill thay
    hoặc tạo cả tệp, add_memory nối vào cuối memory.jsonl. Không sửa
    state.json: checksum memory do bước release tính lại, sửa ở đây sẽ thành
    tệp đổi thứ hai và bị guard từ chối. Giữ nguyên các tệp khác. Từ chối ghi đè thư mục
    ứng viên, skill trùng và thay đổi rỗng bằng ValueError. Lỗi đọc hoặc ghi
    có thể gây OSError. Ví dụ nối 3 dòng memory chỉ đổi 1 tệp và sinh 1 diff.

    Xem docs/GUIDE.md § CP3, docs/CONTRACTS.md § Proposer.
    """
    out_dir = Path(out_dir)
    if out_dir.exists():
        raise ValueError(f"Thư mục ứng viên đã tồn tại: {out_dir}")
    base_dir = Path(base_dir)
    target = base_dir / proposal.target_file
    if proposal.change_type == "add_skill" and target.is_file():
        raise ValueError(f"Skill đã tồn tại: {proposal.target_file}")
    before = target.read_text(encoding="utf-8") if target.is_file() else ""

    shutil.copytree(base_dir, out_dir)
    destination = out_dir / proposal.target_file
    if proposal.change_type == "add_memory":
        existing = destination.read_text(encoding="utf-8")
        addition = proposal.content.strip("\n")
        destination.write_text(existing + ("" if not existing or existing.endswith("\n") else "\n")
                               + addition + "\n", encoding="utf-8")
    else:
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(proposal.content, encoding="utf-8")

    after = destination.read_text(encoding="utf-8")
    if before.replace("\r\n", "\n") == after.replace("\r\n", "\n"):
        raise ValueError("Thay đổi rỗng")
    write_candidate_record(out_dir, proposal, before, after)
    return out_dir
