from dataclasses import dataclass, field
from pathlib import Path


def _default_base_dir() -> Path:
    return Path.home() / ".claude-orchestrator"


@dataclass
class Config:
    base_dir: Path = field(default_factory=_default_base_dir)
    poll_interval: float = 3.0
    max_retries: int = 1

    @property
    def db_path(self) -> Path:
        return self.base_dir / "orchestrator.db"

    @property
    def tasks_dir(self) -> Path:
        return self.base_dir / "tasks"

    def ensure_dirs(self) -> None:
        self.base_dir.mkdir(parents=True, exist_ok=True)
        self.tasks_dir.mkdir(parents=True, exist_ok=True)
