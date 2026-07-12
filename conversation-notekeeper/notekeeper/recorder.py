"""
Audio recorder that captures microphone and system audio simultaneously.

Mic audio  = what you say (default input device, via sounddevice)
System audio = what the other person says (WASAPI loopback via PyAudioWPatch)
"""

import wave
import os
import struct
import threading
from datetime import datetime

import numpy as np
import sounddevice as sd


SAMPLE_RATE = 16000
CHANNELS = 1
DTYPE = "float32"


def _get_pyaudiowpatch():
    """Try to import PyAudioWPatch. Returns the module or None."""
    try:
        import pyaudiowpatch as pyaudio
        return pyaudio
    except ImportError:
        return None


def find_loopback_device():
    """Find a loopback device for capturing system audio.

    Strategy:
    1. PyAudioWPatch: look for WASAPI loopback devices (most reliable)
    2. sounddevice: look for Stereo Mix or virtual cable input devices

    Returns (device_info_dict, method) where method is 'pyaudio' or 'sounddevice',
    or (None, None) if nothing found.
    """
    # Strategy 1: PyAudioWPatch WASAPI loopback
    pyaudio = _get_pyaudiowpatch()
    if pyaudio:
        try:
            p = pyaudio.PyAudio()
            wasapi_info = p.get_host_api_info_by_type(pyaudio.paWASAPI)
            default_speakers = p.get_device_info_by_index(
                wasapi_info["defaultOutputDevice"]
            )

            # Find the loopback device for the default speakers
            for i in range(p.get_device_count()):
                dev = p.get_device_info_by_index(i)
                if dev.get("isLoopbackDevice") and dev["name"].startswith(
                    default_speakers["name"].split(" (")[0]
                ):
                    p.terminate()
                    return dev, "pyaudio"

            # Fallback: any loopback device
            for i in range(p.get_device_count()):
                dev = p.get_device_info_by_index(i)
                if dev.get("isLoopbackDevice"):
                    p.terminate()
                    return dev, "pyaudio"

            p.terminate()
        except Exception:
            pass

    # Strategy 2: sounddevice — Stereo Mix or virtual cable
    try:
        devices = sd.query_devices()
        for i, dev in enumerate(devices):
            name = dev["name"].lower()
            if dev["max_input_channels"] > 0:
                if "stereo mix" in name or "loopback" in name or "what u hear" in name:
                    return {"sd_index": i, **dev}, "sounddevice"
    except Exception:
        pass

    return None, None


def list_audio_devices():
    """Return a formatted string of all audio devices for diagnostics."""
    lines = []

    # sounddevice devices
    devices = sd.query_devices()
    apis = sd.query_hostapis()
    for i, dev in enumerate(devices):
        direction = ""
        if dev["max_input_channels"] > 0:
            direction += "IN"
        if dev["max_output_channels"] > 0:
            direction += "/OUT" if direction else "OUT"
        api_name = apis[dev["hostapi"]]["name"] if dev["hostapi"] < len(apis) else "?"
        lines.append(f"  [{i}] {dev['name']}  ({direction}) [{api_name}]")

    # PyAudioWPatch loopback devices
    pyaudio = _get_pyaudiowpatch()
    if pyaudio:
        try:
            p = pyaudio.PyAudio()
            loopback_devs = []
            for i in range(p.get_device_count()):
                dev = p.get_device_info_by_index(i)
                if dev.get("isLoopbackDevice"):
                    loopback_devs.append(dev)
            p.terminate()
            if loopback_devs:
                lines.append("\n  WASAPI Loopback devices (via PyAudioWPatch):")
                for dev in loopback_devs:
                    lines.append(f"    • {dev['name']}  "
                                 f"({int(dev['defaultSampleRate'])} Hz, "
                                 f"{dev['maxInputChannels']} ch)")
        except Exception:
            pass

    return "\n".join(lines)


class DualRecorder:
    """Records from microphone and system audio (loopback) simultaneously."""

    def __init__(self, output_dir="recordings"):
        self.output_dir = output_dir
        os.makedirs(output_dir, exist_ok=True)

        self.is_recording = False
        self.mic_frames = []
        self.system_frames = []
        self.mic_stream = None
        self.system_stream = None
        self._system_thread = None
        self.lock = threading.Lock()
        self.start_time = None
        self.session_id = None
        self._loopback_rate = SAMPLE_RATE

        self.loopback_info, self._loopback_method = find_loopback_device()

    def _mic_callback(self, indata, frame_count, time_info, status):
        if self.is_recording:
            with self.lock:
                self.mic_frames.append(indata.copy())

    def _system_callback_sd(self, indata, frame_count, time_info, status):
        if self.is_recording:
            with self.lock:
                self.system_frames.append(indata.copy())

    def _pyaudio_loopback_thread(self):
        """Record system audio using PyAudioWPatch in a dedicated thread."""
        import pyaudiowpatch as pyaudio

        p = pyaudio.PyAudio()
        dev = self.loopback_info
        self._loopback_rate = int(dev["defaultSampleRate"])

        # Try channel counts: device's reported input channels, then 2 (stereo), then 1
        channel_options = []
        if dev["maxInputChannels"] > 0:
            channel_options.append(dev["maxInputChannels"])
        for ch in [2, 1]:
            if ch not in channel_options:
                channel_options.append(ch)

        stream = None
        channels = 2
        for ch in channel_options:
            try:
                stream = p.open(
                    format=pyaudio.paFloat32,
                    channels=ch,
                    rate=self._loopback_rate,
                    input=True,
                    input_device_index=dev["index"],
                    frames_per_buffer=1024,
                )
                channels = ch
                break
            except Exception:
                continue

        if stream is None:
            print(f"  Warning: Could not open loopback stream with any channel count")
            p.terminate()
            return

        self.system_stream = stream

        while self.is_recording:
            try:
                data = stream.read(1024, exception_on_overflow=False)
                # Convert raw bytes to numpy array
                float_count = len(data) // 4
                samples = np.array(
                    struct.unpack(f"{float_count}f", data), dtype=np.float32
                )
                if channels > 1:
                    samples = samples.reshape(-1, channels)
                with self.lock:
                    self.system_frames.append(samples)
            except Exception:
                break

        stream.stop_stream()
        stream.close()
        p.terminate()

    def start(self):
        """Start recording from mic and (if available) system audio."""
        if self.is_recording:
            return

        self.mic_frames = []
        self.system_frames = []
        self.start_time = datetime.now()
        self.session_id = self.start_time.strftime("%Y%m%d_%H%M%S")
        self.is_recording = True

        # Mic capture via sounddevice
        self.mic_stream = sd.InputStream(
            samplerate=SAMPLE_RATE,
            channels=CHANNELS,
            dtype=DTYPE,
            callback=self._mic_callback,
        )
        self.mic_stream.start()

        # System audio capture
        if self.loopback_info is not None:
            try:
                if self._loopback_method == "pyaudio":
                    self._system_thread = threading.Thread(
                        target=self._pyaudio_loopback_thread, daemon=True
                    )
                    self._system_thread.start()
                elif self._loopback_method == "sounddevice":
                    idx = self.loopback_info["sd_index"]
                    device_info = sd.query_devices(idx)
                    self._loopback_rate = int(device_info["default_samplerate"])
                    loopback_channels = min(device_info["max_input_channels"], 2)

                    self.system_stream = sd.InputStream(
                        device=idx,
                        samplerate=self._loopback_rate,
                        channels=loopback_channels,
                        dtype=DTYPE,
                        callback=self._system_callback_sd,
                    )
                    self.system_stream.start()
            except Exception as e:
                print(f"  Warning: Could not open loopback device: {e}")
                self.system_stream = None

    def stop(self):
        """Stop recording and save audio to WAV files.

        Returns (mic_path, system_path, duration_seconds).
        system_path may be None if loopback wasn't available.
        """
        if not self.is_recording:
            return None, None, 0

        self.is_recording = False
        duration = (datetime.now() - self.start_time).total_seconds()

        # Stop mic
        if self.mic_stream:
            self.mic_stream.stop()
            self.mic_stream.close()
            self.mic_stream = None

        # Stop system audio
        if self._loopback_method == "pyaudio" and self._system_thread:
            self._system_thread.join(timeout=2)
            self._system_thread = None
            self.system_stream = None
        elif self.system_stream and hasattr(self.system_stream, "stop"):
            self.system_stream.stop()
            self.system_stream.close()
            self.system_stream = None

        mic_path = self._save_wav(
            self.mic_frames, f"{self.session_id}_mic.wav", SAMPLE_RATE
        )

        system_path = None
        if self.system_frames:
            system_path = self._save_wav(
                self.system_frames, f"{self.session_id}_system.wav", self._loopback_rate
            )

        return mic_path, system_path, duration

    def _save_wav(self, frames, filename, sample_rate):
        """Save audio frames to a WAV file. Returns the file path or None."""
        if not frames:
            return None

        filepath = os.path.join(self.output_dir, filename)
        combined = np.concatenate(frames, axis=0)

        # Convert to mono if stereo
        if combined.ndim > 1 and combined.shape[1] > 1:
            combined = np.mean(combined, axis=1)
        elif combined.ndim > 1:
            combined = combined[:, 0]

        # Resample to target rate if needed
        if sample_rate != SAMPLE_RATE:
            num_samples = int(len(combined) * SAMPLE_RATE / sample_rate)
            indices = np.linspace(0, len(combined) - 1, num_samples)
            combined = np.interp(indices, np.arange(len(combined)), combined)

        as_int16 = (combined * 32767).clip(-32768, 32767).astype(np.int16)

        with wave.open(filepath, "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(SAMPLE_RATE)
            wf.writeframes(as_int16.tobytes())

        return filepath

    @property
    def has_loopback(self):
        return self.loopback_info is not None

    @property
    def loopback_name(self):
        if self.loopback_info is None:
            return None
        return self.loopback_info.get("name", "Unknown")

    @property
    def recording_duration(self):
        if self.is_recording and self.start_time:
            return (datetime.now() - self.start_time).total_seconds()
        return 0
