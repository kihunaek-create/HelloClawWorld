import json
import subprocess
from pathlib import Path


def write_task_file(tasks_dir: Path, task: dict) -> Path:
    file_path = tasks_dir / f"{task['id']}.json"
    file_path.write_text(json.dumps(task, indent=2))
    return file_path


def read_task_file(tasks_dir: Path, task_id: int) -> dict | None:
    file_path = tasks_dir / f"{task_id}.json"
    if not file_path.exists():
        return None
    return json.loads(file_path.read_text())


def build_wt_command(task: dict, tasks_dir: Path) -> list[str]:
    task_file = tasks_dir / f"{task['id']}.json"

    prompt = (
        f"You are working on task: {task['name']}\n\n"
        f"Description: {task['description']}\n\n"
        f"When you are done, update the task file at {task_file} — "
        f"set status to 'done' and add an 'outcome' field describing what you accomplished. "
        f"If you encounter an error you cannot resolve, set status to 'failed' and add an "
        f"'error_message' field."
    )

    return [
        "wt", "-w", "0", "new-tab",
        "--title", f"Task: {task['name']}",
        "claude", "--prompt", prompt,
    ]


def get_ready_tasks(tasks: list[dict], done_ids: set[int]) -> list[dict]:
    ready = []
    for task in tasks:
        if task["status"] != "pending":
            continue
        deps = task.get("dependencies", [])
        if all(dep_id in done_ids for dep_id in deps):
            ready.append(task)
    return ready


def dispatch_task(task: dict, tasks_dir: Path) -> None:
    task["status"] = "running"
    write_task_file(tasks_dir, task)
    cmd = build_wt_command(task, tasks_dir)
    subprocess.Popen(cmd, creationflags=subprocess.CREATE_NEW_PROCESS_GROUP)


def poll_task_files(tasks_dir: Path, running_ids: set[int]) -> list[dict]:
    updates = []
    for task_id in running_ids:
        data = read_task_file(tasks_dir, task_id)
        if data and data.get("status") in ("done", "failed"):
            updates.append(data)
    return updates
