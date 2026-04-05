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


from textual.app import ComposeResult
from textual.screen import Screen
from textual.widgets import DataTable, Footer, Header, Input, Static
from textual.binding import Binding


APPROVAL_COLUMNS = ("#", "Task", "Category", "Value", "Diff", "Comp", "Prio", "Deps")
STATUS_COLUMNS = ("ID", "Task", "Status")


class ApprovalScreen(Screen):
    BINDINGS = [
        Binding("a", "approve", "Approve all"),
        Binding("q", "quit_screen", "Cancel"),
    ]

    def __init__(self, subtasks: list[dict]) -> None:
        super().__init__()
        self.subtasks = subtasks

    def compose(self) -> ComposeResult:
        yield Header()
        yield Static("Review proposed tasks. [a]pprove [e #]dit [d #]elete [m #,#]erge [q]uit")
        table = DataTable(id="approval-table")
        yield table
        yield Input(placeholder="Command (a/e #/d #/m #,#/q)...", id="approval-input")
        yield Footer()

    def on_mount(self) -> None:
        table = self.query_one("#approval-table", DataTable)
        for col in APPROVAL_COLUMNS:
            table.add_column(col, key=col)
        for i, subtask in enumerate(self.subtasks, 1):
            table.add_row(*format_approval_row(i, subtask))

    def on_input_submitted(self, event: Input.Submitted) -> None:
        action = parse_approval_input(event.value)
        if action is None:
            return
        if action.kind == "approve":
            self.dismiss(self.subtasks)
        elif action.kind == "quit":
            self.dismiss(None)
        elif action.kind == "delete":
            idx = action.args[0] - 1
            if 0 <= idx < len(self.subtasks):
                self.subtasks.pop(idx)
                self._refresh_table()
        elif action.kind == "merge":
            ids = [a - 1 for a in action.args]
            if all(0 <= i < len(self.subtasks) for i in ids) and len(ids) >= 2:
                base = self.subtasks[ids[0]]
                for i in sorted(ids[1:], reverse=True):
                    merged = self.subtasks.pop(i)
                    base["description"] += f"\n\nAlso: {merged['description']}"
                    base["name"] += f" + {merged['name']}"
                self._refresh_table()
        event.input.value = ""

    def _refresh_table(self) -> None:
        table = self.query_one("#approval-table", DataTable)
        table.clear()
        for i, subtask in enumerate(self.subtasks, 1):
            table.add_row(*format_approval_row(i, subtask))

    def action_approve(self) -> None:
        self.dismiss(self.subtasks)

    def action_quit_screen(self) -> None:
        self.dismiss(None)


class MonitorScreen(Screen):
    BINDINGS = [
        Binding("v", "view_task", "View task"),
        Binding("k", "kill_task", "Kill task"),
        Binding("r", "retry_task", "Retry task"),
        Binding("n", "new_request", "New request"),
        Binding("l", "show_learning", "Learning"),
        Binding("q", "quit_app", "Quit"),
    ]

    def __init__(self) -> None:
        super().__init__()
        self.active_tasks: list[dict] = []

    def compose(self) -> ComposeResult:
        yield Header()
        yield Static("Claude Orchestrator", id="title")
        table = DataTable(id="status-table", cursor_type="row")
        yield table
        yield Static("[v]iew  [k]ill  [r]etry  [n]ew request  [l]earning  [q]uit", id="controls")
        yield Footer()

    def on_mount(self) -> None:
        table = self.query_one("#status-table", DataTable)
        for col in STATUS_COLUMNS:
            table.add_column(col, key=col)

    def refresh_tasks(self, tasks: list[dict]) -> None:
        self.active_tasks = tasks
        table = self.query_one("#status-table", DataTable)
        table.clear()
        for task in tasks:
            table.add_row(*format_status_row(task), key=str(task["id"]))

    def _get_selected_task(self) -> dict | None:
        table = self.query_one("#status-table", DataTable)
        if table.cursor_row is not None and table.cursor_row < len(self.active_tasks):
            return self.active_tasks[table.cursor_row]
        return None

    def action_view_task(self) -> None:
        task = self._get_selected_task()
        if task:
            self.app.push_screen(TaskDetailScreen(task))

    def action_kill_task(self) -> None:
        task = self._get_selected_task()
        if task and task["status"] == "running":
            self.post_message(self.TaskAction(action="kill", task_id=task["id"]))

    def action_retry_task(self) -> None:
        task = self._get_selected_task()
        if task and task["status"] == "failed":
            self.post_message(self.TaskAction(action="retry", task_id=task["id"]))

    def action_new_request(self) -> None:
        self.app.pop_screen()

    def action_show_learning(self) -> None:
        self.app.push_screen(LearningScreen())

    def action_quit_app(self) -> None:
        self.app.exit()

    class TaskAction:
        def __init__(self, action: str, task_id: int) -> None:
            self.action = action
            self.task_id = task_id


class TaskDetailScreen(Screen):
    BINDINGS = [Binding("escape", "go_back", "Back")]

    def __init__(self, task: dict) -> None:
        super().__init__()
        self.task = task

    def compose(self) -> ComposeResult:
        yield Header()
        info = (
            f"Task #{self.task['id']}: {self.task['name']}\n"
            f"Status: {self.task['status']}\n"
            f"Category: {self.task.get('category', 'N/A')}\n\n"
            f"Description:\n{self.task.get('description', 'N/A')}"
        )
        if self.task.get("outcome"):
            info += f"\n\nOutcome:\n{self.task['outcome']}"
        if self.task.get("error_message"):
            info += f"\n\nError:\n{self.task['error_message']}"
        yield Static(info)
        yield Static("Press Escape to go back")
        yield Footer()

    def action_go_back(self) -> None:
        self.app.pop_screen()


class LearningScreen(Screen):
    BINDINGS = [Binding("escape", "go_back", "Back")]

    def __init__(self, bias_table: dict[str, dict[str, float]] | None = None) -> None:
        super().__init__()
        self.bias_table = bias_table or {}

    def compose(self) -> ComposeResult:
        yield Header()
        yield Static("Learning Bias — Average score offsets per category")
        table = DataTable(id="learning-table")
        yield table
        yield Static("Press Escape to go back")
        yield Footer()

    def on_mount(self) -> None:
        table = self.query_one("#learning-table", DataTable)
        table.add_column("Category")
        table.add_column("Value")
        table.add_column("Difficulty")
        table.add_column("Complexity")
        table.add_column("Priority")

        for category, biases in self.bias_table.items():
            table.add_row(
                category,
                f"{biases.get('value', 0):+.1f}",
                f"{biases.get('difficulty', 0):+.1f}",
                f"{biases.get('complexity', 0):+.1f}",
                f"{biases.get('priority', 0):+.1f}",
            )

    def action_go_back(self) -> None:
        self.app.pop_screen()
