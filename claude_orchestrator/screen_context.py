import ctypes
import sys

# App profile patterns for IT support context detection
APP_PROFILES = {
    "remote_access": ["ScreenConnect", "Quick Assist", "RDP", "Remote Desktop"],
    "ticketing": ["ServiceNow", "ticket"],
    "communication": ["Microsoft Teams", "Outlook", "Slack"],
    "troubleshooting": ["Event Viewer", "Device Manager", "PowerShell", "regedit", "Task Manager"],
    "documentation": ["Word", "OneNote", "Notepad++"],
}


def _get_foreground_title() -> str:
    if sys.platform != "win32":
        return ""
    user32 = ctypes.windll.user32
    hwnd = user32.GetForegroundWindow()
    buf = ctypes.create_unicode_buffer(256)
    user32.GetWindowTextW(hwnd, buf, 256)
    return buf.value


def _enumerate_windows() -> list[dict]:
    if sys.platform != "win32":
        return []

    user32 = ctypes.windll.user32
    windows = []

    def callback(hwnd, _):
        if not user32.IsWindowVisible(hwnd):
            return True
        buf = ctypes.create_unicode_buffer(256)
        user32.GetWindowTextW(hwnd, buf, 256)
        title = buf.value.strip()
        if title:
            windows.append({"hwnd": hwnd, "title": title})
        return True

    enum_func = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_int, ctypes.c_int)
    user32.EnumWindows(enum_func(callback), 0)
    return windows


def _match_category(title: str, patterns: list[str]) -> bool:
    title_lower = title.lower()
    return any(p.lower() in title_lower for p in patterns)


def detect_work_phase(app_titles: list[str]) -> str | None:
    categories_present = set()
    for title in app_titles:
        for category, patterns in APP_PROFILES.items():
            if _match_category(title, patterns):
                categories_present.add(category)

    has_remote = "remote_access" in categories_present
    has_ticket = "ticketing" in categories_present
    has_comms = "communication" in categories_present
    has_troubleshoot = "troubleshooting" in categories_present

    if (has_remote or has_ticket) and has_troubleshoot:
        return "actively troubleshooting a ticket"

    if has_comms and not has_ticket:
        return "in a meeting or call"

    troubleshoot_count = sum(
        1 for title in app_titles
        if _match_category(title, APP_PROFILES["troubleshooting"])
    )
    if troubleshoot_count >= 2:
        return "deep diagnosis"

    return None


def get_screen_context() -> dict:
    windows = _enumerate_windows()
    app_titles = [w["title"] for w in windows]

    return {
        "active_window": _get_foreground_title(),
        "open_apps": app_titles,
        "screenshot_path": None,
        "inferred_context": detect_work_phase(app_titles),
    }
