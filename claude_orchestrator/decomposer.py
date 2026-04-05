import json
import re


SYSTEM_PROMPT = """You are a task decomposition engine. Given a user request and their current screen context, break the request into concrete subtasks.

Return ONLY valid JSON matching this schema:
{
  "subtasks": [
    {
      "name": "Short task name",
      "description": "What the Claude worker session should accomplish",
      "category": "dev|research|communication|debug|review|other",
      "scores": {
        "value": 1-5,
        "difficulty": 1-5,
        "complexity": 1-5,
        "priority": 1-5
      },
      "dependencies": [],
      "estimated_tokens": 10000
    }
  ]
}

Categories:
- dev: code writing, module building, feature implementation
- research: investigating APIs, reading docs, exploring options
- communication: drafting emails, messages, client-facing text
- debug: troubleshooting, diagnosing errors, log analysis
- review: code review, spec review, verification
- other: anything else

Scoring (1-5):
- value: 1=nice-to-have, 5=critical
- difficulty: 1=trivial, 5=very hard
- complexity: 1=single step, 5=many moving parts
- priority: 1=can wait, 5=do now

Each subtask should be a self-contained unit of work that a Claude CLI session can complete in one sitting. Prefer fewer, larger tasks over many tiny ones."""


def build_prompt(request: str, screen_context: dict, bias: dict[str, float]) -> str:
    parts = [f"User request: {request}"]

    if screen_context.get("active_window"):
        parts.append(f"Active window: {screen_context['active_window']}")
    if screen_context.get("open_apps"):
        parts.append(f"Open applications: {', '.join(screen_context['open_apps'])}")
    if screen_context.get("inferred_context"):
        parts.append(f"Inferred work context: {screen_context['inferred_context']}")

    if bias:
        bias_lines = [f"  {field}: {offset:+.1f}" for field, offset in bias.items()]
        parts.append(
            "Score bias from user history (apply these offsets to your raw scores):\n"
            + "\n".join(bias_lines)
        )

    return "\n\n".join(parts)


def parse_decomposition(raw_text: str) -> list[dict]:
    # Try direct JSON parse first
    try:
        data = json.loads(raw_text)
        return data["subtasks"]
    except (json.JSONDecodeError, KeyError):
        pass

    # Try extracting JSON from markdown code block
    match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", raw_text, re.DOTALL)
    if match:
        try:
            data = json.loads(match.group(1))
            return data["subtasks"]
        except (json.JSONDecodeError, KeyError):
            pass

    raise ValueError(f"Could not parse decomposition from API response")


def decompose_request(
    client,
    request: str,
    screen_context: dict,
    bias: dict[str, float],
) -> list[dict]:
    user_prompt = build_prompt(request, screen_context, bias)

    response = client.messages.create(
        model="claude-sonnet-4-20250514",
        max_tokens=4096,
        system=SYSTEM_PROMPT,
        messages=[{"role": "user", "content": user_prompt}],
    )

    return parse_decomposition(response.content[0].text)


def diagnose_failure(client, task: dict, error_message: str) -> str:
    """Send a failed task + error to Claude for diagnosis. Returns an adjusted prompt."""
    response = client.messages.create(
        model="claude-sonnet-4-20250514",
        max_tokens=2048,
        system="You are a task failure analyst. Given a task that failed and the error, produce a corrected task description that avoids the failure. Return ONLY the corrected description text.",
        messages=[{"role": "user", "content": (
            f"Task: {task['name']}\n"
            f"Original description: {task['description']}\n"
            f"Error: {error_message}\n\n"
            f"Produce a corrected description that addresses this failure."
        )}],
    )
    return response.content[0].text
