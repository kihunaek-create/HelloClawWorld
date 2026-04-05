from unittest.mock import patch, MagicMock
from claude_orchestrator.screen_context import get_screen_context, detect_work_phase


def test_get_screen_context_returns_expected_keys():
    with patch("claude_orchestrator.screen_context._enumerate_windows") as mock_enum:
        mock_enum.return_value = [
            {"hwnd": 1, "title": "Windows Terminal"},
            {"hwnd": 2, "title": "Google Chrome"},
        ]
        with patch("claude_orchestrator.screen_context._get_foreground_title") as mock_fg:
            mock_fg.return_value = "Windows Terminal"

            ctx = get_screen_context()

    assert "active_window" in ctx
    assert "open_apps" in ctx
    assert "screenshot_path" in ctx
    assert "inferred_context" in ctx
    assert ctx["active_window"] == "Windows Terminal"
    assert "Windows Terminal" in ctx["open_apps"]
    assert "Google Chrome" in ctx["open_apps"]


def test_get_screen_context_screenshot_is_none():
    with patch("claude_orchestrator.screen_context._enumerate_windows") as mock_enum:
        mock_enum.return_value = []
        with patch("claude_orchestrator.screen_context._get_foreground_title") as mock_fg:
            mock_fg.return_value = ""
            ctx = get_screen_context()

    assert ctx["screenshot_path"] is None


def test_detect_work_phase_troubleshooting():
    apps = ["ScreenConnect", "ServiceNow - Chrome", "Event Viewer"]
    phase = detect_work_phase(apps)
    assert phase == "actively troubleshooting a ticket"


def test_detect_work_phase_meeting():
    apps = ["Microsoft Teams", "Outlook"]
    phase = detect_work_phase(apps)
    assert phase == "in a meeting or call"


def test_detect_work_phase_deep_diagnosis():
    apps = ["Event Viewer", "Device Manager", "PowerShell"]
    phase = detect_work_phase(apps)
    assert phase == "deep diagnosis"


def test_detect_work_phase_unknown():
    apps = ["Notepad"]
    phase = detect_work_phase(apps)
    assert phase is None
