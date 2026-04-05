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


def test_create_request(tmp_db):
    request_id = tmp_db.create_request(
        raw_text="Build a voice recorder",
        decomposition=[{"name": "task1"}],
        screen_context={"active_window": "VS Code"}
    )
    assert request_id == 1


def test_get_request(tmp_db):
    request_id = tmp_db.create_request(
        raw_text="Build a voice recorder",
        decomposition=[{"name": "task1"}],
        screen_context={"active_window": "VS Code"}
    )
    req = tmp_db.get_request(request_id)
    assert req["raw_text"] == "Build a voice recorder"
    assert req["decomposition"] == [{"name": "task1"}]
    assert req["screen_context"] == {"active_window": "VS Code"}


def test_record_adjustment(tmp_db):
    task_id = tmp_db.create_task(
        name="Test", description="Test", category="dev",
        value=5, difficulty=3, complexity=3, priority=5,
        parent_request_id=None, dependencies=[]
    )
    tmp_db.record_adjustment(
        task_id=task_id,
        category="dev",
        field="difficulty",
        ai_proposed=3,
        user_set=1
    )
    adjustments = tmp_db.get_adjustments_by_category("dev")
    assert len(adjustments) == 1
    assert adjustments[0]["field"] == "difficulty"
    assert adjustments[0]["ai_proposed"] == 3
    assert adjustments[0]["user_set"] == 1


def test_get_resumable_tasks(tmp_db):
    id_a = tmp_db.create_task(
        name="Running task", description="A", category="dev",
        value=1, difficulty=1, complexity=1, priority=1,
        parent_request_id=None, dependencies=[]
    )
    id_b = tmp_db.create_task(
        name="Pending task", description="B", category="dev",
        value=1, difficulty=1, complexity=1, priority=1,
        parent_request_id=None, dependencies=[]
    )
    id_c = tmp_db.create_task(
        name="Done task", description="C", category="dev",
        value=1, difficulty=1, complexity=1, priority=1,
        parent_request_id=None, dependencies=[]
    )
    tmp_db.update_task_status(id_a, "running")
    tmp_db.complete_task(id_c, outcome="Finished")

    resumable = tmp_db.get_resumable_tasks()
    names = [t["name"] for t in resumable]
    assert "Running task" in names
    assert "Pending task" in names
    assert "Done task" not in names
