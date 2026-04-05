# Claude Orchestrator

A terminal-based orchestrator that takes natural language requests, breaks them into scored subtasks, and dispatches parallel Claude CLI sessions in Windows Terminal tabs.

## What It Does

1. **You describe what you need** in plain English
2. **Claude decomposes it** into concrete subtasks with priority scores
3. **You review and approve** via an interactive table — edit scores, merge tasks, delete what's unnecessary
4. **It spawns parallel Claude sessions** as Windows Terminal tabs, each working on a subtask
5. **A live dashboard** tracks progress, auto-retries failures, and unblocks dependent tasks

## Features

- **Interactive approval workflow** — review, edit, merge, or delete proposed tasks before they run
- **Learning layer** — tracks your score adjustments and applies bias to future proposals
- **Screen awareness** — detects open IT tools (ScreenConnect, ServiceNow, Event Viewer, etc.) to infer work context
- **Session resume** — picks up where you left off if you close the terminal
- **Self-healing** — diagnoses failed tasks via Claude and re-dispatches with adjusted prompts

## Quick Start

```bash
pip install -e ".[dev]"
export ANTHROPIC_API_KEY=sk-ant-...
claude-orchestrator
```

## Architecture

```
                          +------------------+
                          |   TUI (Textual)  |
                          |  Request prompt  |
                          |  Approval table  |
                          |  Live dashboard  |
                          +--------+---------+
                                   |
                  +----------------+----------------+
                  |                |                 |
          +-------v------+ +------v-------+ +-------v--------+
          |  Decomposer  | |   Scorer     | | Screen Context |
          |  Claude API  | |  Learn bias  | |  Win32 API     |
          +--------------+ +--------------+ +----------------+
                  |
          +-------v------+
          |  Dispatcher   |
          |  wt new-tab   |
          |  Poll workers |
          +-------+------+
                  |
          +-------v------+
          | State Engine  |
          |   SQLite      |
          +--------------+
```

## Tech Stack

- Python 3.12+
- [Textual](https://textual.textualize.io/) for the TUI
- [Anthropic SDK](https://github.com/anthropics/anthropic-sdk-python) for Claude API
- SQLite for persistence
- Windows Terminal + Claude CLI for worker sessions

## Development

```bash
pip install -e ".[dev]"
python -m pytest tests/ -v
```

52 tests covering all modules.

## License

MIT
