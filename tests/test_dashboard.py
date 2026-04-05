import pytest
from claude_orchestrator.dashboard import (
    format_approval_row,
    format_status_row,
    ApprovalAction,
    parse_approval_input,
)


def test_format_approval_row():
    subtask = {
        "name": "Build audio capture",
        "category": "dev",
        "scores": {"value": 5, "difficulty": 3, "complexity": 3, "priority": 5},
        "dependencies": [],
    }
    row = format_approval_row(1, subtask)
    assert row[0] == 1
    assert row[1] == "Build audio capture"
    assert row[2] == "dev"
    assert row[3] == 5  # value
    assert row[4] == 3  # difficulty


def test_format_status_row_running():
    task = {"id": 1, "name": "Build audio", "status": "running"}
    row = format_status_row(task)
    assert row[0] == 1
    assert row[1] == "Build audio"
    assert "running" in row[2]


def test_format_status_row_done():
    task = {"id": 2, "name": "Research API", "status": "done"}
    row = format_status_row(task)
    assert "done" in row[2].lower() or "✓" in row[2]


def test_parse_approval_input_approve():
    action = parse_approval_input("a")
    assert action == ApprovalAction(kind="approve", args=[])


def test_parse_approval_input_edit():
    action = parse_approval_input("e 2")
    assert action == ApprovalAction(kind="edit", args=[2])


def test_parse_approval_input_delete():
    action = parse_approval_input("d 3")
    assert action == ApprovalAction(kind="delete", args=[3])


def test_parse_approval_input_merge():
    action = parse_approval_input("m 1,2")
    assert action == ApprovalAction(kind="merge", args=[1, 2])


def test_parse_approval_input_quit():
    action = parse_approval_input("q")
    assert action == ApprovalAction(kind="quit", args=[])


def test_parse_approval_input_invalid():
    action = parse_approval_input("xyz")
    assert action is None
