from dataclasses import dataclass


@dataclass
class ApprovalAction:
    kind: str  # approve, edit, delete, merge, reorder, quit
    args: list


def format_approval_row(index: int, subtask: dict) -> tuple:
    scores = subtask["scores"]
    deps = subtask.get("dependencies", [])
    dep_str = ", ".join(str(d) for d in deps) if deps else "—"
    return (
        index,
        subtask["name"],
        subtask["category"],
        scores["value"],
        scores["difficulty"],
        scores["complexity"],
        scores["priority"],
        dep_str,
    )


def format_status_row(task: dict) -> tuple:
    status = task["status"]
    if status == "done":
        display = "done ✓"
    elif status == "failed":
        display = "failed ✗"
    else:
        display = status
    return (task["id"], task["name"], display)


def parse_approval_input(text: str) -> ApprovalAction | None:
    text = text.strip().lower()
    if not text:
        return None

    command = text[0]
    rest = text[1:].strip()

    if command == "a":
        return ApprovalAction(kind="approve", args=[])
    elif command == "q":
        return ApprovalAction(kind="quit", args=[])
    elif command == "e" and rest:
        try:
            return ApprovalAction(kind="edit", args=[int(rest)])
        except ValueError:
            return None
    elif command == "d" and rest:
        try:
            return ApprovalAction(kind="delete", args=[int(rest)])
        except ValueError:
            return None
    elif command == "m" and rest:
        try:
            ids = [int(x.strip()) for x in rest.split(",")]
            return ApprovalAction(kind="merge", args=ids)
        except ValueError:
            return None
    elif command == "r":
        return ApprovalAction(kind="reorder", args=[])

    return None
