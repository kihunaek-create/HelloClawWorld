import json
from pathlib import Path
from unittest.mock import patch, MagicMock
from claude_orchestrator.dispatcher import (
    write_task_file,
    read_task_file,
    build_wt_command,
    get_ready_tasks,
    poll_task_files,
)


def test_write_task_file(tmp_path):
    task = {
        "id": 1,
        "name": "Build audio capture",
        "description": "Record mic audio",
        "status": "pending",
    }
    write_task_file(tmp_path, task)
    file_path = tmp_path / "1.json"
    assert file_path.exists()

    data = json.loads(file_path.read_text())
    assert data["id"] == 1
    assert data["status"] == "pending"


def test_read_task_file(tmp_path):
    task = {"id": 1, "name": "Test", "status": "running"}
    (tmp_path / "1.json").write_text(json.dumps(task))

    result = read_task_file(tmp_path, 1)
    assert result["name"] == "Test"


def test_read_task_file_missing_returns_none(tmp_path):
    result = read_task_file(tmp_path, 999)
    assert result is None


def test_build_wt_command():
    task = {
        "id": 1,
        "name": "Build audio capture",
        "description": "Record mic and system audio using WASAPI",
    }
    cmd = build_wt_command(task, tasks_dir=Path("/fake/tasks"))
    assert "wt" in cmd[0]
    assert "new-tab" in cmd
    assert "Build audio capture" in " ".join(cmd)


def test_get_ready_tasks_no_deps():
    tasks = [
        {"id": 1, "name": "A", "status": "pending", "dependencies": []},
        {"id": 2, "name": "B", "status": "pending", "dependencies": []},
    ]
    done_ids = set()
    ready = get_ready_tasks(tasks, done_ids)
    assert len(ready) == 2


def test_get_ready_tasks_with_deps():
    tasks = [
        {"id": 1, "name": "A", "status": "pending", "dependencies": []},
        {"id": 2, "name": "B", "status": "pending", "dependencies": [1]},
    ]
    done_ids = set()
    ready = get_ready_tasks(tasks, done_ids)
    assert len(ready) == 1
    assert ready[0]["id"] == 1


def test_get_ready_tasks_dep_satisfied():
    tasks = [
        {"id": 2, "name": "B", "status": "pending", "dependencies": [1]},
    ]
    done_ids = {1}
    ready = get_ready_tasks(tasks, done_ids)
    assert len(ready) == 1
    assert ready[0]["id"] == 2


def test_poll_task_files_detects_done(tmp_path):
    task_data = {"id": 1, "name": "Test", "status": "done", "outcome": "Success"}
    (tmp_path / "1.json").write_text(json.dumps(task_data))

    updates = poll_task_files(tmp_path, running_ids={1})
    assert len(updates) == 1
    assert updates[0]["id"] == 1
    assert updates[0]["status"] == "done"


def test_poll_task_files_ignores_still_running(tmp_path):
    task_data = {"id": 1, "name": "Test", "status": "running"}
    (tmp_path / "1.json").write_text(json.dumps(task_data))

    updates = poll_task_files(tmp_path, running_ids={1})
    assert len(updates) == 0
