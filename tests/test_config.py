from pathlib import Path


def test_config_default_paths(tmp_path):
    from claude_orchestrator.config import Config

    config = Config(base_dir=tmp_path)

    assert config.base_dir == tmp_path
    assert config.db_path == tmp_path / "orchestrator.db"
    assert config.tasks_dir == tmp_path / "tasks"


def test_config_defaults():
    from claude_orchestrator.config import Config

    config = Config(base_dir=Path("/fake"))

    assert config.poll_interval == 3.0
    assert config.max_retries == 1


def test_config_creates_directories(tmp_path):
    from claude_orchestrator.config import Config

    config = Config(base_dir=tmp_path)
    config.ensure_dirs()

    assert config.tasks_dir.is_dir()
