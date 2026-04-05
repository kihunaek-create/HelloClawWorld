import json


def test_initialize_creates_tables(tmp_db):
    cursor = tmp_db.conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"
    )
    tables = [row[0] for row in cursor.fetchall()]
    assert "adjustments" in tables
    assert "requests" in tables
    assert "tasks" in tables


def test_create_task(tmp_db):
    task_id = tmp_db.create_task(
        name="Build audio capture",
        description="Record mic and system audio",
        category="dev",
        value=5,
        difficulty=3,
        complexity=3,
        priority=5,
        parent_request_id=None,
        dependencies=[]
    )
    assert task_id == 1


def test_get_task(tmp_db):
    task_id = tmp_db.create_task(
        name="Build audio capture",
        description="Record mic and system audio",
        category="dev",
        value=5,
        difficulty=3,
        complexity=3,
        priority=5,
        parent_request_id=None,
        dependencies=[]
    )
    task = tmp_db.get_task(task_id)
    assert task["name"] == "Build audio capture"
    assert task["category"] == "dev"
    assert task["status"] == "pending"
    assert task["dependencies"] == []


def test_update_task_status(tmp_db):
    task_id = tmp_db.create_task(
        name="Test task",
        description="A test",
        category="dev",
        value=1, difficulty=1, complexity=1, priority=1,
        parent_request_id=None,
        dependencies=[]
    )
    tmp_db.update_task_status(task_id, "running")
    task = tmp_db.get_task(task_id)
    assert task["status"] == "running"


def test_update_task_status_sets_started_at(tmp_db):
    task_id = tmp_db.create_task(
        name="Test task",
        description="A test",
        category="dev",
        value=1, difficulty=1, complexity=1, priority=1,
        parent_request_id=None,
        dependencies=[]
    )
    tmp_db.update_task_status(task_id, "running")
    task = tmp_db.get_task(task_id)
    assert task["started_at"] is not None


def test_update_task_status_sets_completed_at(tmp_db):
    task_id = tmp_db.create_task(
        name="Test task",
        description="A test",
        category="dev",
        value=1, difficulty=1, complexity=1, priority=1,
        parent_request_id=None,
        dependencies=[]
    )
    tmp_db.update_task_status(task_id, "running")
    tmp_db.update_task_status(task_id, "done")
    task = tmp_db.get_task(task_id)
    assert task["completed_at"] is not None


def test_get_tasks_by_status(tmp_db):
    tmp_db.create_task(
        name="Task A", description="A", category="dev",
        value=1, difficulty=1, complexity=1, priority=1,
        parent_request_id=None, dependencies=[]
    )
    id_b = tmp_db.create_task(
        name="Task B", description="B", category="dev",
        value=2, difficulty=2, complexity=2, priority=2,
        parent_request_id=None, dependencies=[]
    )
    tmp_db.update_task_status(id_b, "running")

    running = tmp_db.get_tasks_by_status("running")
    assert len(running) == 1
    assert running[0]["name"] == "Task B"


def test_complete_task_with_outcome(tmp_db):
    task_id = tmp_db.create_task(
        name="Test task", description="A test", category="dev",
        value=1, difficulty=1, complexity=1, priority=1,
        parent_request_id=None, dependencies=[]
    )
    tmp_db.update_task_status(task_id, "running")
    tmp_db.complete_task(task_id, outcome="Created the module successfully")
    task = tmp_db.get_task(task_id)
    assert task["status"] == "done"
    assert task["outcome"] == "Created the module successfully"


def test_fail_task_with_error(tmp_db):
    task_id = tmp_db.create_task(
        name="Test task", description="A test", category="dev",
        value=1, difficulty=1, complexity=1, priority=1,
        parent_request_id=None, dependencies=[]
    )
    tmp_db.update_task_status(task_id, "running")
    tmp_db.fail_task(task_id, error_message="Claude session crashed")
    task = tmp_db.get_task(task_id)
    assert task["status"] == "failed"
    assert task["error_message"] == "Claude session crashed"
