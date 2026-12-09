import math

# Cho sẵn: TraceRow.from_dict (harness/contracts.py) kiểm schema, kiểu và token
# của một dòng trace. paired_bootstrap_ci (harness/stats.py) cố định cách lấy mẫu.
from harness.contracts import TraceRow
from harness.stats import paired_bootstrap_ci


class EvidenceError(ValueError):
    pass


def _expected_pair_order(task_ids: list[str]) -> dict[str, int]:
    """Cặp thứ i dùng pair_order 2i và 2i+1; i chẵn thì v0 chạy trước."""
    expected = {}
    for index, task_id in enumerate(sorted(task_ids)):
        if index % 2 == 0:
            expected[task_id] = (2 * index, 2 * index + 1)
        else:
            expected[task_id] = (2 * index + 1, 2 * index)
    return expected


def check_integrity(base: list[dict], cand: list[dict], lock: dict) -> None:
    """Nhận hai trace val và khóa tương ứng, trả None khi bằng chứng hợp lệ.

    lock có tasks (map task_id sang sha256, protected, family), lock_hash,
    base_hash, cand_hash, evaluator_hash, budget_hash. Mọi vi phạm sau, và mọi
    dòng làm TraceRow.from_dict ném lỗi, đều gây EvidenceError:

    1. Mỗi nhánh có đúng tập task_id của lock, không thiếu, trùng hoặc thừa.
    2. split là "val", version là "v0" ở base và "v1" ở cand.
    3. config_hash bằng base_hash hoặc cand_hash theo nhánh; task_hash, family,
       protected khớp mục tác vụ; evaluator_hash, budget_hash, lock_hash khớp.
    4. usage.call_ids là list gồm 1 đến 3 phần tử khác nhau.
    5. Cả hai nhánh cùng một bộ (mode, model, seed, run_id).
    6. pair_order: sắp task_id, cặp thứ i (từ 0) dùng hai số 2i và 2i+1. i chẵn
       thì v0 nhận 2i, i lẻ thì v1 nhận 2i. Ví dụ task a: v0=0, v1=1; task b:
       v1=2, v0=3.

    Ví dụ 39 trong 40 task_id là lỗi, CLI ghi ERROR và thoát 2.

    Xem docs/GUIDE.md § CP4, docs/CONTRACTS.md § Bằng chứng gate.
    """
    lock_tasks = lock.get("tasks")
    if not isinstance(lock_tasks, dict) or not lock_tasks:
        raise EvidenceError("Lock không có danh sách tác vụ")

    branches = [("v0", base, lock.get("base_hash")), ("v1", cand, lock.get("cand_hash"))]
    checked: dict[str, list[dict]] = {}
    for version, rows, config_hash in branches:
        parsed = []
        for row in rows:
            try:
                parsed.append(TraceRow.from_dict(row).to_dict())
            except (ValueError, TypeError) as exc:
                raise EvidenceError(f"Trace {version} sai hợp đồng: {exc}") from exc
        ids = [row["task_id"] for row in parsed]
        if len(ids) != len(set(ids)):
            raise EvidenceError(f"Trace {version} có task_id trùng")
        if set(ids) != set(lock_tasks):
            raise EvidenceError(f"Trace {version} không khớp tập task_id của lock")
        for row in parsed:
            task = lock_tasks[row["task_id"]]
            if row["split"] != "val":
                raise EvidenceError(f"Trace {version} có split khác val: {row['task_id']}")
            if row["version"] != version:
                raise EvidenceError(f"Trace {version} có version sai: {row['task_id']}")
            if row["config_hash"] != config_hash:
                raise EvidenceError(f"config_hash không khớp lock ở {version}: {row['task_id']}")
            if (row["task_hash"] != task["sha256"] or row["family"] != task["family"]
                    or row["protected"] != task["protected"]):
                raise EvidenceError(f"Metadata tác vụ không khớp lock ở {version}: {row['task_id']}")
            if (row["evaluator_hash"] != lock.get("evaluator_hash")
                    or row["budget_hash"] != lock.get("budget_hash")
                    or row["lock_hash"] != lock.get("lock_hash")):
                raise EvidenceError(f"Hash khóa không khớp ở {version}: {row['task_id']}")
            call_ids = row["usage"].get("call_ids")
            if (not isinstance(call_ids, list) or not 1 <= len(call_ids) <= 3
                    or len(set(call_ids)) != len(call_ids)):
                raise EvidenceError(f"call_ids không hợp lệ ở {version}: {row['task_id']}")
        checked[version] = parsed

    for version in ("v0", "v1"):
        marks = {(row["mode"], row["model"], row["seed"], row["run_id"]) for row in checked[version]}
        if len(marks) != 1:
            raise EvidenceError(f"Nhánh {version} chạy trong nhiều điều kiện đo khác nhau")
    if ({(row["mode"], row["model"], row["seed"], row["run_id"]) for row in checked["v0"]}
            != {(row["mode"], row["model"], row["seed"], row["run_id"]) for row in checked["v1"]}):
        raise EvidenceError("Hai nhánh không cùng mode, model, seed và run_id")

    expected = _expected_pair_order(sorted(lock_tasks))
    for version, offset in (("v0", 0), ("v1", 1)):
        by_order = {row["task_id"]: row["pair_order"] for row in checked[version]}
        for task_id, orders in expected.items():
            if by_order[task_id] != orders[offset]:
                raise EvidenceError(f"pair_order sai ở {version}: {task_id}")


def paired_table(base, cand, protected: set[str]) -> dict:
    """Nhận hai trace đã kiểm và tập ID protected, trả bảng kết quả ghép cặp.

    Khóa kết quả gồm n11, b, c, n00, c_protected và flips. Ghép theo task_id
    dù thứ tự list khác nhau. Không có cặp đổi kết quả thì flips rỗng.
    Ví dụ 2 cặp từ trượt thành đạt và 1 cặp protected từ đạt thành trượt
    cho b=2, c=1, c_protected=1. Bằng chứng lỗi thuộc check_integrity.

    Xem docs/STATS.md § Bảng ghép cặp.
    """
    base_pass = {row["task_id"]: row for row in base}
    cand_pass = {row["task_id"]: row for row in cand}
    table = {"n11": 0, "b": 0, "c": 0, "n00": 0, "c_protected": 0, "flips": []}
    for task_id in sorted(base_pass):
        passed0 = base_pass[task_id]["passed"]
        passed1 = cand_pass[task_id]["passed"]
        if passed0 and passed1:
            table["n11"] += 1
        elif passed0:
            table["c"] += 1
            table["c_protected"] += int(task_id in protected)
            table["flips"].append({"task_id": task_id, "family": base_pass[task_id]["family"],
                                   "direction": "c", "protected": task_id in protected})
        elif passed1:
            table["b"] += 1
            table["flips"].append({"task_id": task_id, "family": base_pass[task_id]["family"],
                                   "direction": "b", "protected": task_id in protected})
        else:
            table["n00"] += 1
    return table


def mcnemar_exact(b: int, c: int) -> float:
    """Nhận số nguyên không âm b, c và trả xác suất McNemar exact hai phía.

    Giá trị nằm trong [0, 1]. Không có cặp bất đồng thì p=1. Đầu vào ngoài
    miền gây ValueError. Ví dụ b=10, c=4 cho p xấp xỉ 0,1796.

    Xem docs/STATS.md § McNemar exact.
    """
    if type(b) is not int or type(c) is not int or b < 0 or c < 0:
        raise ValueError("b và c phải là số nguyên không âm")
    m = b + c
    if m == 0:
        return 1.0
    tail = sum(math.comb(m, i) for i in range(min(b, c) + 1)) / 2 ** m
    return min(1.0, 2 * tail)


def decide(stats: dict, prereg: dict) -> tuple[str, list[str]]:
    """Nhận thống kê val hợp lệ và ngưỡng khóa, trả quyết định cùng lý do.

    ACCEPT khi thỏa mọi ngưỡng gate, danh sách lý do khi đó rỗng hoặc chứa
    ghi chú. REJECT trả đúng một chuỗi tiếng Việt cho mỗi ngưỡng bị vi phạm,
    chỉ áp alpha nếu require_significance bật. Giá trị bằng
    ngưỡng được chấp nhận. Ví dụ gain=3 với min_net_gain=4 cho REJECT,
    CLI thoát 1. EvidenceError và ERROR thuộc bước kiểm bằng chứng.

    Xem docs/BENCHMARK.md § Ngưỡng, docs/CONTRACTS.md § Bằng chứng gate.
    """
    reasons = []
    if stats["b"] - stats["c"] < prereg["min_net_gain"]:
        reasons.append(f"Tăng ròng b − c = {stats['b'] - stats['c']} dưới ngưỡng min_net_gain = {prereg['min_net_gain']}")
    if stats["c"] > prereg["max_broken"]:
        reasons.append(f"Số bài bị làm hỏng c = {stats['c']} vượt ngưỡng max_broken = {prereg['max_broken']}")
    if stats["c_protected"] > prereg["max_protected_broken"]:
        reasons.append(f"Số bài protected bị làm hỏng = {stats['c_protected']} vượt ngưỡng max_protected_broken = {prereg['max_protected_broken']}")
    if stats["critical"] > prereg["max_critical"]:
        reasons.append(f"Số lỗi nghiêm trọng critical = {stats['critical']} vượt ngưỡng max_critical = {prereg['max_critical']}")
    if stats["token_increase_pct"] > prereg["max_token_increase_pct"]:
        reasons.append(f"Tăng token {stats['token_increase_pct']:.2f}% vượt ngưỡng max_token_increase_pct = {prereg['max_token_increase_pct']}%")
    if prereg["require_significance"] and stats["p_value"] > prereg["alpha"]:
        reasons.append(f"p = {stats['p_value']:.4f} vượt alpha = {prereg['alpha']}")
    return ("REJECT", reasons) if reasons else ("ACCEPT", [])
