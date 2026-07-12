# Conversation NoteKeeper

Record both sides of your work calls, transcribe the audio locally with Whisper, and save timestamped notes — all with a single hotkey.

**Ctrl+Shift+K** to start recording. **Ctrl+Shift+K** again to stop, transcribe, and save.

## What It Does

- Records your **microphone** (what you say) and **system audio** (what the other person says) simultaneously
- Captures system audio via **WASAPI loopback** using PyAudioWPatch — no virtual cables needed
- Transcribes both audio streams using **faster-whisper** (local, offline, free — nothing is sent to the cloud)
- **Filler word removal** — automatically strips "um", "uh", "ah", etc. from transcripts
- Uses word-level timestamps to split speech at natural pauses, producing a **back-and-forth conversation transcript**
- Labels speakers as **"You"** and **"Them"** and interleaves them chronologically
- Saves notes as timestamped Markdown files in a `notes/` folder
- Shows a **system tray icon** (green = idle, red = recording)
- Works with any call app — Ooma, Teams, Zoom, Discord, Google Meet, etc.

## Requirements

- **Windows 10/11** (WASAPI loopback is used for system audio capture)
- **Python 3.9+**
- A working microphone

## Installation

### 1. Clone the repository

```bash
git clone https://github.com/kihunaek-create/conversation-notekeeper.git
cd conversation-notekeeper
```

### 2. Create a virtual environment (recommended)

```bash
python -m venv venv
venv\Scripts\activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

This installs:

| Package | Purpose |
|---------|---------|
| `sounddevice` | Microphone audio capture |
| `PyAudioWPatch` | System audio capture via WASAPI loopback |
| `faster-whisper` | Local speech-to-text transcription (Whisper) |
| `numpy` | Audio data processing |
| `keyboard` | Global hotkey support (Ctrl+Shift+K) |
| `pystray` | System tray icon |
| `Pillow` | Icon image generation for the tray |

### 4. First run — model download

On first run, the Whisper model will be downloaded automatically from Hugging Face (~500 MB for the default `small` model). This only happens once.

> **Note:** You may see a warning about unauthenticated HuggingFace requests and symlinks. These are harmless and do not affect functionality.

## Usage

### Basic usage

```bash
python run.py
```

Or double-click **`run.bat`** in File Explorer.

### Command-line options

```bash
# Use a different model
python run.py --model base

# Keep the audio WAV files after transcription
python run.py --keep-audio

# List your audio devices (for troubleshooting)
python run.py --list-devices
```

### Recording workflow

1. Start the app — it lists your audio devices and shows whether loopback was detected
2. Press **Ctrl+Shift+K** to start recording (tray icon turns red)
3. Have your call — speak naturally, switch windows freely
4. Press **Ctrl+Shift+K** again to stop (tray icon turns green)
5. The app transcribes both audio streams and saves a Markdown note
6. The transcript is printed to the console and saved to `notes/`

### Whisper model sizes

| Model | Download | Speed | Accuracy |
|-------|----------|-------|----------|
| `tiny` | ~75 MB | Fastest | Good for clear audio |
| `base` | ~150 MB | Fast | Good balance |
| `small` | ~500 MB | Moderate | **Default — good accuracy** |
| `medium` | ~1.5 GB | Slow | High accuracy |
| `large-v3` | ~3 GB | Slowest | Best accuracy |

## Output

Notes are saved to the `notes/` folder as Markdown:

```
notes/
  call_2026-05-24_02-30-15.md
  call_2026-05-24_03-45-00.md
```

Each file contains a conversation transcript with timestamps and speaker labels:

```markdown
# Call Notes — May 24, 2026 at 02:30 PM

**Duration:** 5m 23s
**Source:** Mic + System Audio

---

## Transcript

[0:02] You: Hey, how's the project going?
[0:05] Them: It's going well, we finished the API yesterday.
[0:09] You: Great, and what about the frontend?
[0:12] Them: We're about halfway through the component refactor.
[0:18] You: OK, let's talk about the timeline for that.
```

## System Audio (Loopback) Setup

The app uses **PyAudioWPatch** to capture system audio through WASAPI loopback. This works automatically on most Windows systems — it finds your default speakers and creates a loopback capture device.

On startup, you should see something like:

```
✓ System audio capture: Speakers (G733 Gaming Headset) [Loopback]
```

### If loopback is not detected

If the app shows `No loopback device found`:

1. **Make sure PyAudioWPatch is installed:**
   ```bash
   pip install PyAudioWPatch
   ```

2. **Enable Stereo Mix** (fallback method):
   Right-click the speaker icon in your taskbar > Sounds > Recording tab > right-click empty space > "Show Disabled Devices" > enable "Stereo Mix"

3. **Or install VB-Audio Virtual Cable** (free):
   [vb-audio.com/Cable](https://vb-audio.com/Cable/) — set it as your default playback device

### Choosing the right loopback device

If you have multiple audio outputs (e.g., headphones, speakers, monitors), the app captures from your **default playback device**. Make sure the audio from your call is playing through that device.

## Troubleshooting

### `No module named 'faster_whisper'`

```bash
pip install faster-whisper
```

### `No module named 'pyaudiowpatch'`

```bash
pip install PyAudioWPatch
```

### Hotkey (Ctrl+Shift+K) doesn't work

The `keyboard` library may need elevated privileges on some machines. Try running your terminal as **Administrator**.

### Only mic audio is captured (no system audio)

- Check that the loopback device is detected at startup (look for the `✓ System audio capture:` message)
- Make sure audio is playing through your **default** speakers/headphones during the call
- Run `python run.py --list-devices` to see which devices are available

### Transcription is slow

- Use a smaller model: `python run.py --model tiny`
- The model only loads once per session — subsequent recordings transcribe faster

### Symlink warning on first run

The HuggingFace Hub warning about symlinks is cosmetic. To suppress it, either:
- Enable **Developer Mode** in Windows Settings > System > For developers
- Or set the environment variable `HF_HUB_DISABLE_SYMLINKS_WARNING=1`

## Project Structure

```
conversation-notekeeper/
├── run.py              # Entry point
├── run.bat             # Windows double-click launcher
├── requirements.txt    # Python dependencies
├── README.md
├── .gitignore
└── notekeeper/
    ├── __init__.py
    ├── app.py          # Main application loop, hotkey handling, CLI
    ├── recorder.py     # Dual audio capture (mic via sounddevice + system via PyAudioWPatch)
    ├── transcriber.py  # Whisper transcription with word-level timestamps and pause splitting
    ├── notes.py        # Markdown note file generation
    └── tray.py         # System tray icon (green/red status)
```

## How It Works

1. **Mic capture**: Uses `sounddevice` to open an input stream on your default microphone at 16 kHz
2. **System capture**: Uses `PyAudioWPatch` to open a WASAPI loopback stream on your default speakers — this captures all audio playing through them
3. **Recording**: Both streams run simultaneously in separate threads, appending audio chunks to buffers
4. **Saving**: When you stop recording, both buffers are saved as temporary WAV files (resampled to 16 kHz mono for Whisper)
5. **Transcription**: `faster-whisper` transcribes each WAV file separately with word-level timestamps
6. **Splitting**: Long segments are split at natural pauses (>0.8s gaps between words) so the two speakers interleave properly
7. **Filler removal**: Words like "um", "uh", "ah" are stripped from the transcript
8. **Merging**: All segments from both streams are sorted chronologically and labeled "You" / "Them"
9. **Note saving**: The merged transcript is written to a Markdown file in `notes/`

## License

MIT
