"""
Optional system tray icon for visual recording status.

Uses pystray to show a red/green icon in the Windows system tray.
Falls back gracefully if pystray or Pillow aren't installed.
"""

import threading


def _create_icon_image(color):
    """Create a simple colored circle icon."""
    from PIL import Image, ImageDraw

    size = 64
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    draw.ellipse([4, 4, size - 4, size - 4], fill=color, outline="white", width=2)
    return img


class TrayIcon:
    """System tray icon that shows recording status."""

    def __init__(self):
        self._icon = None
        self._thread = None
        self._available = False

        try:
            import pystray
            from PIL import Image

            self._available = True
        except ImportError:
            pass

    @property
    def available(self):
        return self._available

    def start(self, on_quit=None):
        if not self._available:
            return

        import pystray

        idle_image = _create_icon_image("green")

        menu = pystray.Menu(
            pystray.MenuItem("Conversation NoteKeeper", None, enabled=False),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("Quit", lambda: self._on_quit(on_quit)),
        )

        self._icon = pystray.Icon(
            "notekeeper",
            idle_image,
            "NoteKeeper — Idle",
            menu,
        )

        self._thread = threading.Thread(target=self._icon.run, daemon=True)
        self._thread.start()

    def set_recording(self, is_recording):
        if not self._available or not self._icon:
            return

        if is_recording:
            self._icon.icon = _create_icon_image("red")
            self._icon.title = "NoteKeeper — RECORDING"
        else:
            self._icon.icon = _create_icon_image("green")
            self._icon.title = "NoteKeeper — Idle"

    def stop(self):
        if self._icon:
            self._icon.stop()

    def _on_quit(self, callback):
        self.stop()
        if callback:
            callback()
