import asyncio
from anthropic import Anthropic
from textual.app import App, ComposeResult
from textual.widgets import Footer, Header, Input, Static

from claude_orchestrator.config import Config
from claude_orchestrator.dashboard import ApprovalScreen, MonitorScreen
from claude_orchestrator.decomposer import decompose_request, diagnose_failure
from claude_orchestrator.dispatcher import (
    dispatch_task,
    get_ready_tasks,
    poll_task_files,
    write_task_file,
)
from claude_orchestrator.scorer import apply_bias, calculate_bias
from claude_orchestrator.screen_context import get_screen_context
from claude_orchestrator.state import StateEngine


class OrchestratorApp(App):
    CSS = """
    #prompt-label { margin: 1 0; }
    #request-input { margin: 0 1; }
    #resume-label { margin: 1 0; color: yellow; }
    """

    BINDINGS = [("q", "quit", "Quit")]
    TITLE = "Claude Orchestrator"

    def __init__(self) -> None:
        super().__init__()
        self.config = Config()
        self.config.ensure_dirs()
        self.state = StateEngine(self.config)
        self.state.initialize()
        self.client = Anthropic()
        self.running_ids: set[int] = set()
        self.retry_counts: dict[int, int] = {}
        self._poll_task: asyncio.Task | None = None

    def compose(self) -> ComposeResult:
        yield Header()
        yield Static("What do you need done?", id="prompt-label")
        yield Input(placeholder="Describe your request...", id="request-input")
        yield Footer()

    def on_mount(self) -> None:
        resumable = self.state.get_resumable_tasks()
        if resumable:
            count = len(resumable)
            label = self.query_one("#prompt-label", Static)
            label.update(
                f"Found {count} task(s) from last session. "
                f"Type 'resume' to continue or enter a new request."
            )

    async def on_input_submitted(self, event: Input.Submitted) -> None:
        request_text = event.value.strip()
        if not request_text:
            return
        event.input.value = ""

        if request_text.lower() == "resume":
            await self._resume_session()
            return

        screen_ctx = get_screen_context()
        bias_by_category: dict[str, dict[str, float]] = {}

        try:
            subtasks = decompose_request(
                client=self.client,
                request=request_text,
                screen_context=screen_ctx,
                bias={},
            )
        except Exception as e:
            self.notify(f"Decomposition failed: {e}", severity="error")
            return

        for st in subtasks:
            cat = st.get("category", "other")
            if cat not in bias_by_category:
                adjustments = self.state.get_adjustments_by_category(cat)
                bias_by_category[cat] = calculate_bias(adjustments)
            st["scores"] = apply_bias(st["scores"], bias_by_category[cat])

        request_id = self.state.create_request(
            raw_text=request_text,
            decomposition=subtasks,
            screen_context=screen_ctx,
        )

        approved = await self.push_screen_wait(ApprovalScreen(subtasks))
        if approved is None:
            self.notify("Request cancelled")
            return

        await self._dispatch_approved(approved, request_id)

    async def _dispatch_approved(self, subtasks: list[dict], request_id: int) -> None:
        db_tasks = []
        for st in subtasks:
            scores = st["scores"]
            task_id = self.state.create_task(
                name=st["name"],
                description=st["description"],
                category=st.get("category", "other"),
                value=scores["value"],
                difficulty=scores["difficulty"],
                complexity=scores["complexity"],
                priority=scores["priority"],
                parent_request_id=request_id,
                dependencies=st.get("dependencies", []),
            )
            task = self.state.get_task(task_id)
            db_tasks.append(task)

        done_ids = set()
        ready = get_ready_tasks(db_tasks, done_ids)
        for task in ready:
            self.state.update_task_status(task["id"], "running")
            write_task_file(self.config.tasks_dir, task)
            dispatch_task(task, self.config.tasks_dir)
            self.running_ids.add(task["id"])

        monitor = MonitorScreen()
        self.push_screen(monitor)
        monitor.refresh_tasks([self.state.get_task(t["id"]) for t in db_tasks])
        self._start_polling(monitor, db_tasks)

    def _start_polling(self, monitor: MonitorScreen, all_tasks: list[dict]) -> None:
        async def poll_loop():
            done_ids: set[int] = set()
            while self.running_ids:
                await asyncio.sleep(self.config.poll_interval)

                updates = poll_task_files(self.config.tasks_dir, self.running_ids)
                for update in updates:
                    tid = update["id"]
                    if update["status"] == "done":
                        self.state.complete_task(tid, update.get("outcome", ""))
                        self.running_ids.discard(tid)
                        done_ids.add(tid)
                    elif update["status"] == "failed":
                        error = update.get("error_message", "Unknown error")
                        retries = self.retry_counts.get(tid, 0)
                        if retries < self.config.max_retries:
                            self.retry_counts[tid] = retries + 1
                            task = self.state.get_task(tid)
                            try:
                                new_desc = diagnose_failure(self.client, task, error)
                                self.state.conn.execute(
                                    "UPDATE tasks SET description = ?, status = 'pending' WHERE id = ?",
                                    (new_desc, tid)
                                )
                                self.state.conn.commit()
                                updated_task = self.state.get_task(tid)
                                self.state.update_task_status(tid, "running")
                                write_task_file(self.config.tasks_dir, updated_task)
                                dispatch_task(updated_task, self.config.tasks_dir)
                                self.notify(f"Task {tid} failed — auto-retrying with adjusted prompt")
                            except Exception:
                                self.state.fail_task(tid, error)
                                self.running_ids.discard(tid)
                                self.notify(f"Task {tid} failed, retry also failed: {error}", severity="error")
                        else:
                            self.state.fail_task(tid, error)
                            self.running_ids.discard(tid)
                            self.notify(f"Task {tid} failed (no retries left): {error}", severity="error")

                pending = self.state.get_tasks_by_status("pending")
                newly_ready = get_ready_tasks(pending, done_ids)
                for task in newly_ready:
                    self.state.update_task_status(task["id"], "running")
                    write_task_file(self.config.tasks_dir, task)
                    dispatch_task(task, self.config.tasks_dir)
                    self.running_ids.add(task["id"])

                current = [
                    self.state.get_task(t["id"]) for t in all_tasks
                ]
                monitor.refresh_tasks(current)

        self._poll_task = asyncio.create_task(poll_loop())

    async def _resume_session(self) -> None:
        resumable = self.state.get_resumable_tasks()
        if not resumable:
            self.notify("No tasks to resume")
            return

        for task in resumable:
            if task["status"] == "running":
                self.running_ids.add(task["id"])
            elif task["status"] == "pending":
                done_ids = {
                    t["id"] for t in self.state.get_tasks_by_status("done")
                }
                if all(d in done_ids for d in task["dependencies"]):
                    self.state.update_task_status(task["id"], "running")
                    dispatch_task(task, self.config.tasks_dir)
                    self.running_ids.add(task["id"])

        monitor = MonitorScreen()
        self.push_screen(monitor)
        monitor.refresh_tasks(resumable)
        self._start_polling(monitor, resumable)

    def on_unmount(self) -> None:
        if self._poll_task:
            self._poll_task.cancel()
        self.state.close()


def run() -> None:
    app = OrchestratorApp()
    app.run()


if __name__ == "__main__":
    run()
