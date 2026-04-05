import pytest
import sqlite3
from pathlib import Path
from claude_orchestrator.config import Config


@pytest.fixture
def tmp_config(tmp_path):
    """Config that uses a temporary directory instead of ~/.claude-orchestrator/"""
    return Config(base_dir=tmp_path)


@pytest.fixture
def tmp_db(tmp_config):
    """Fresh SQLite connection using a temporary database file."""
    from claude_orchestrator.state import StateEngine
    engine = StateEngine(tmp_config)
    engine.initialize()
    return engine
