import json
from unittest.mock import patch, MagicMock
from claude_orchestrator.decomposer import build_prompt, parse_decomposition, decompose_request


def test_build_prompt_includes_request():
    prompt = build_prompt(
        request="Build a voice recorder",
        screen_context={"active_window": "VS Code", "open_apps": ["VS Code"]},
        bias={}
    )
    assert "Build a voice recorder" in prompt
    assert "VS Code" in prompt


def test_build_prompt_includes_bias():
    prompt = build_prompt(
        request="Fix the login bug",
        screen_context={"active_window": "", "open_apps": []},
        bias={"difficulty": -1.5}
    )
    assert "difficulty" in prompt
    assert "-1.5" in prompt


def test_parse_decomposition_valid_json():
    raw = json.dumps({
        "subtasks": [
            {
                "name": "Build audio module",
                "description": "Record mic audio",
                "category": "dev",
                "scores": {"value": 5, "difficulty": 3, "complexity": 3, "priority": 5},
                "dependencies": [],
                "estimated_tokens": 15000
            }
        ]
    })
    subtasks = parse_decomposition(raw)
    assert len(subtasks) == 1
    assert subtasks[0]["name"] == "Build audio module"
    assert subtasks[0]["scores"]["value"] == 5


def test_parse_decomposition_extracts_json_from_markdown():
    raw = "Here's the breakdown:\n```json\n" + json.dumps({
        "subtasks": [{"name": "Task A", "description": "Do A", "category": "dev",
                       "scores": {"value": 3, "difficulty": 2, "complexity": 1, "priority": 4},
                       "dependencies": [], "estimated_tokens": 5000}]
    }) + "\n```\nLet me know if you need changes."
    subtasks = parse_decomposition(raw)
    assert len(subtasks) == 1


def test_parse_decomposition_invalid_json_raises():
    import pytest
    with pytest.raises(ValueError, match="parse"):
        parse_decomposition("not json at all")


def test_decompose_request_calls_api():
    mock_response = MagicMock()
    mock_response.content = [MagicMock()]
    mock_response.content[0].text = json.dumps({
        "subtasks": [{
            "name": "Task 1", "description": "Do thing", "category": "dev",
            "scores": {"value": 3, "difficulty": 2, "complexity": 1, "priority": 4},
            "dependencies": [], "estimated_tokens": 5000
        }]
    })

    mock_client = MagicMock()
    mock_client.messages.create.return_value = mock_response

    subtasks = decompose_request(
        client=mock_client,
        request="Build something",
        screen_context={"active_window": "", "open_apps": []},
        bias={}
    )
    assert len(subtasks) == 1
    assert subtasks[0]["name"] == "Task 1"
    mock_client.messages.create.assert_called_once()


def test_diagnose_failure_returns_adjusted_description():
    from claude_orchestrator.decomposer import diagnose_failure

    mock_response = MagicMock()
    mock_response.content = [MagicMock()]
    mock_response.content[0].text = "Corrected: use WASAPI loopback instead of default input"

    mock_client = MagicMock()
    mock_client.messages.create.return_value = mock_response

    result = diagnose_failure(
        client=mock_client,
        task={"name": "Build audio", "description": "Record audio"},
        error_message="No default input device"
    )
    assert "WASAPI" in result
    mock_client.messages.create.assert_called_once()
