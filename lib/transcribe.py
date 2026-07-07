"""Word-level transcription via faster-whisper.

Usage:
    python3 lib/transcribe.py <audio_or_video_path> [model_size] > words.json

Outputs a JSON array: [{"word": "hello", "start": 0.12, "end": 0.45, "emphasize": false}, ...]
"emphasize" defaults to false. Edit the JSON (or pass --emphasize-words) before
running captions.py to control which words get the accent-color pop in the
tiktok_bold caption style.
"""
import json
import sys

from faster_whisper import WhisperModel

_MODEL_CACHE = {}


def get_model(model_size="small"):
    if model_size not in _MODEL_CACHE:
        _MODEL_CACHE[model_size] = WhisperModel(model_size, device="cpu", compute_type="int8")
    return _MODEL_CACHE[model_size]


def transcribe_words(media_path, model_size="small"):
    model = get_model(model_size)
    segments, _ = model.transcribe(media_path, word_timestamps=True, vad_filter=True)
    words = []
    for segment in segments:
        for w in segment.words:
            text = w.word.strip()
            if not text:
                continue
            words.append({"word": text, "start": round(w.start, 3), "end": round(w.end, 3), "emphasize": False})
    return words


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("usage: transcribe.py <media_path> [model_size]", file=sys.stderr)
        sys.exit(1)
    media_path = sys.argv[1]
    model_size = sys.argv[2] if len(sys.argv) > 2 else "small"
    words = transcribe_words(media_path, model_size)
    json.dump(words, sys.stdout, indent=2)
