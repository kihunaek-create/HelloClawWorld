"""
Save transcriptions as timestamped markdown note files.
"""

import os
from datetime import datetime


NOTES_DIR = "notes"


def save_note(segments, full_text, duration_seconds, had_system_audio=False):
    """Save a transcription as a markdown file.

    Returns the path to the saved note.
    """
    os.makedirs(NOTES_DIR, exist_ok=True)

    now = datetime.now()
    filename = now.strftime("call_%Y-%m-%d_%H-%M-%S.md")
    filepath = os.path.join(NOTES_DIR, filename)

    minutes = int(duration_seconds) // 60
    seconds = int(duration_seconds) % 60

    sources = "Mic + System Audio" if had_system_audio else "Mic Only"

    with open(filepath, "w", encoding="utf-8") as f:
        f.write(f"# Call Notes — {now.strftime('%B %d, %Y at %I:%M %p')}\n\n")
        f.write(f"**Duration:** {minutes}m {seconds}s\n")
        f.write(f"**Source:** {sources}\n\n")
        f.write("---\n\n")
        f.write("## Transcript\n\n")
        f.write(full_text if full_text else "*No speech detected.*")
        f.write("\n")

    return filepath


def list_notes():
    """Return a list of existing note files, newest first."""
    if not os.path.exists(NOTES_DIR):
        return []
    files = [
        os.path.join(NOTES_DIR, f)
        for f in os.listdir(NOTES_DIR)
        if f.endswith(".md")
    ]
    files.sort(reverse=True)
    return files
