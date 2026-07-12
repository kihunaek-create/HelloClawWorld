"""
Conversation NoteKeeper — main application.

Ctrl+Shift+K to start/stop recording.
Records mic + system audio, transcribes, and saves as markdown notes.
"""

import sys
import threading

import keyboard

from notekeeper.recorder import DualRecorder, list_audio_devices
from notekeeper.transcriber import Transcriber
from notekeeper.notes import save_note
from notekeeper.tray import TrayIcon


BANNER = r"""
  ╔═══════════════════════════════════════════════╗
  ║       Conversation NoteKeeper                 ║
  ║  Record calls. Transcribe. Keep notes.        ║
  ╚═══════════════════════════════════════════════╝
"""

HOTKEY = "ctrl+shift+k"


class NoteKeeperApp:
    def __init__(self, whisper_model="small", keep_audio=False):
        self.recorder = DualRecorder(output_dir="recordings")
        self.transcriber = Transcriber(model_size=whisper_model)
        self.tray = TrayIcon()
        self.keep_audio = keep_audio
        self._processing = False

    def toggle_recording(self):
        if self._processing:
            print("  Still processing previous recording, please wait...")
            return

        if not self.recorder.is_recording:
            self._start_recording()
        else:
            self._stop_recording()

    def _start_recording(self):
        self.recorder.start()
        self.tray.set_recording(True)
        print("\n  ● RECORDING — speak naturally, switch windows freely")
        if self.recorder.has_loopback:
            print(f"    Capturing: Microphone + System Audio ({self.recorder.loopback_name})")
        else:
            print("    Capturing: Microphone only (no loopback device found)")
        print(f"    Press {HOTKEY.upper()} again to stop\n")

    def _stop_recording(self):
        self.tray.set_recording(False)
        print("\n  ■ STOPPED — saving and transcribing...\n")
        self._processing = True

        mic_path, system_path, duration = self.recorder.stop()

        if duration < 1:
            print("  Recording too short, discarding.\n")
            self.transcriber.cleanup_audio(mic_path, system_path)
            self._processing = False
            return

        thread = threading.Thread(
            target=self._process_recording,
            args=(mic_path, system_path, duration),
            daemon=True,
        )
        thread.start()

    def _process_recording(self, mic_path, system_path, duration):
        try:
            segments, full_text = self.transcriber.transcribe_conversation(
                mic_path, system_path
            )

            if full_text:
                note_path = save_note(
                    segments, full_text, duration, had_system_audio=system_path is not None
                )
                print(f"  Note saved: {note_path}")
                print("  ─── Transcript ───")
                for line in full_text.split("\n"):
                    print(f"  {line}")
                print("  ──────────────────\n")
            else:
                print("  No speech detected in recording.\n")

            if not self.keep_audio:
                self.transcriber.cleanup_audio(mic_path, system_path)

        except Exception as e:
            print(f"  Error during transcription: {e}\n")
        finally:
            self._processing = False
            print(f"  Ready — press {HOTKEY.upper()} to record\n")

    def run(self):
        print(BANNER)

        print("  Audio devices:")
        print(list_audio_devices())
        print()

        if self.recorder.has_loopback:
            print(f"  ✓ System audio capture: {self.recorder.loopback_name}")
        else:
            print("  ✗ No loopback device found — only mic will be recorded")
            print("    Tip: Install PyAudioWPatch for WASAPI loopback support:")
            print("      pip install PyAudioWPatch")
        print()

        print(f"  Whisper model: {self.transcriber.model_size}")
        print(f"  Notes folder:  notes/")
        print(f"  Keep audio:    {'Yes' if self.keep_audio else 'No (deleted after transcription)'}")
        print()
        print(f"  Press {HOTKEY.upper()} to start/stop recording")
        print("  Press Ctrl+C to exit\n")

        self.tray.start(on_quit=lambda: sys.exit(0))
        if self.tray.available:
            print("  ✓ System tray icon active\n")

        keyboard.add_hotkey(HOTKEY, self.toggle_recording, suppress=True)

        try:
            keyboard.wait()
        except KeyboardInterrupt:
            if self.recorder.is_recording:
                print("\n  Stopping recording before exit...")
                self.recorder.stop()
            self.tray.stop()
            print("  Goodbye.\n")


def main():
    import argparse

    parser = argparse.ArgumentParser(
        description="Conversation NoteKeeper — record calls, transcribe, save notes"
    )
    parser.add_argument(
        "--model",
        default="small",
        choices=["tiny", "base", "small", "medium", "large-v3"],
        help="Whisper model size (default: small).",
    )
    parser.add_argument(
        "--keep-audio",
        action="store_true",
        help="Keep WAV files after transcription (default: delete them)",
    )
    parser.add_argument(
        "--list-devices",
        action="store_true",
        help="List audio devices and exit",
    )

    args = parser.parse_args()

    if args.list_devices:
        print("Audio devices:\n")
        print(list_audio_devices())
        sys.exit(0)

    app = NoteKeeperApp(whisper_model=args.model, keep_audio=args.keep_audio)
    app.run()


if __name__ == "__main__":
    main()
