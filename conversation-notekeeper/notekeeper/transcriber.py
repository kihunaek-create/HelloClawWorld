"""
Audio transcription using faster-whisper (local, offline, CPU).

Transcribes mic and system audio separately, then merges them into
a chronological conversation with speaker labels.
"""

import os
import re
from datetime import timedelta


FILLER_WORDS = re.compile(
    r'\b(um+|uh+|ah+|er+|hm+|mm+|mhm+|uhh+|umm+|ahh+)\b',
    re.IGNORECASE,
)


def clean_text(text):
    """Remove filler words and clean up extra whitespace."""
    text = FILLER_WORDS.sub('', text)
    text = re.sub(r'\s{2,}', ' ', text)
    text = re.sub(r'\s([,.])', r'\1', text)
    return text.strip()


def format_timestamp(seconds):
    """Convert seconds to HH:MM:SS format."""
    td = timedelta(seconds=int(seconds))
    total_seconds = int(td.total_seconds())
    hours = total_seconds // 3600
    minutes = (total_seconds % 3600) // 60
    secs = total_seconds % 60
    if hours:
        return f"{hours:d}:{minutes:02d}:{secs:02d}"
    return f"{minutes:d}:{secs:02d}"


class Transcriber:
    """Transcribes audio files using faster-whisper on CPU."""

    def __init__(self, model_size="small"):
        self.model_size = model_size
        self._model = None

    def _get_model(self):
        if self._model is None:
            print(f"  Loading Whisper model '{self.model_size}'...")
            try:
                from faster_whisper import WhisperModel
            except ImportError:
                raise ImportError(
                    "faster-whisper is not installed. Run:\n"
                    "  pip install faster-whisper"
                )

            self._model = WhisperModel(
                self.model_size,
                device="cpu",
                compute_type="int8",
            )
            print("  Model loaded.")
        return self._model

    def transcribe_file(self, audio_path, label="Speaker"):
        """Transcribe a single audio file.

        Uses word-level timestamps to split long segments at natural pauses,
        producing shorter segments that interleave better when merging
        mic and system audio chronologically.

        Returns a list of (start_seconds, end_seconds, label, text) tuples.
        """
        if not audio_path or not os.path.exists(audio_path):
            return []

        model = self._get_model()
        segments, info = model.transcribe(
            audio_path,
            beam_size=5,
            language="en",
            word_timestamps=True,
            vad_filter=True,
            vad_parameters=dict(
                min_silence_duration_ms=300,
                speech_pad_ms=150,
            ),
        )

        results = []
        for seg in segments:
            if not seg.words:
                text = seg.text.strip()
                if text:
                    results.append((seg.start, seg.end, label, text))
                continue

            results.extend(
                self._split_segment_by_pauses(seg.words, label, pause_threshold=0.8)
            )

        return results

    def _split_segment_by_pauses(self, words, label, pause_threshold=0.8):
        """Split a segment's words into sub-segments at natural pauses.

        Groups words together until there's a gap longer than pause_threshold
        seconds between consecutive words, then starts a new sub-segment.
        """
        if not words:
            return []

        results = []
        current_words = [words[0]]

        for prev, word in zip(words, words[1:]):
            gap = word.start - prev.end
            if gap >= pause_threshold:
                text = "".join(w.word for w in current_words).strip()
                if text:
                    results.append((
                        current_words[0].start,
                        current_words[-1].end,
                        label,
                        text,
                    ))
                current_words = [word]
            else:
                current_words.append(word)

        if current_words:
            text = "".join(w.word for w in current_words).strip()
            if text:
                results.append((
                    current_words[0].start,
                    current_words[-1].end,
                    label,
                    text,
                ))

        return results

    def transcribe_conversation(self, mic_path, system_path=None):
        """Transcribe both audio sources and merge into a conversation.

        Returns (segments, full_text) where segments is a list of
        (start, end, speaker, text) tuples sorted chronologically.
        """
        print("  Transcribing your audio (mic)...")
        mic_segments = self.transcribe_file(mic_path, label="You")

        system_segments = []
        if system_path:
            print("  Transcribing other party (system audio)...")
            system_segments = self.transcribe_file(system_path, label="Them")

        all_segments = mic_segments + system_segments
        all_segments.sort(key=lambda s: s[0])

        cleaned = []
        for start, end, speaker, text in all_segments:
            text = clean_text(text)
            if text:
                cleaned.append((start, end, speaker, text))

        lines = []
        for start, end, speaker, text in cleaned:
            ts = format_timestamp(start)
            lines.append(f"[{ts}] {speaker}: {text}")

        full_text = "\n".join(lines)
        return cleaned, full_text

    def cleanup_audio(self, *paths):
        """Delete temporary audio files."""
        for path in paths:
            if path and os.path.exists(path):
                try:
                    os.remove(path)
                except OSError:
                    pass
