#!/usr/bin/env python3
"""End-to-end social clip renderer.

Cuts a window from a source video, transcribes it, burns in trend-style
captions plus an optional hook-text overlay for the first N seconds, and
reframes to a target aspect ratio (default 9:16 vertical).

Example:
    python3 scripts/render.py \\
        --input scratch/source.mp4 \\
        --output output/clip1.mp4 \\
        --start 00:01:12 --end 00:01:42 \\
        --hook "NOBODY TELLS YOU THIS" \\
        --caption-style tiktok_bold \\
        --reframe crop \\
        --emphasize "nobody,secret,never"

Word timestamps are written to <output>.words.json before rendering so you
can inspect/edit emphasis flags and re-run captions.py + a manual ffmpeg
pass if you want a second pass without re-transcribing.
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from lib import captions, ffmpeg_utils, transcribe


def parse_timestamp(value):
    parts = value.split(":")
    parts = [float(p) for p in parts]
    while len(parts) < 3:
        parts.insert(0, 0.0)
    h, m, s = parts
    return h * 3600 + m * 60 + s


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--input", required=True)
    p.add_argument("--output", required=True)
    p.add_argument("--start", default="00:00:00")
    p.add_argument("--end", default=None, help="defaults to full source duration")
    p.add_argument("--hook", default=None, help="short hook line burned in for --hook-duration seconds")
    p.add_argument("--hook-duration", type=float, default=1.5)
    p.add_argument("--caption-style", choices=["tiktok_bold", "clean"], default="tiktok_bold")
    p.add_argument("--reframe", choices=["crop", "pad", "blur-pad"], default="crop")
    p.add_argument("--width", type=int, default=1080)
    p.add_argument("--height", type=int, default=1920)
    p.add_argument("--whisper-model", default="small")
    p.add_argument("--emphasize", default="", help="comma-separated words to accent-highlight (tiktok_bold style)")
    p.add_argument("--no-captions", action="store_true")
    args = p.parse_args()

    info = ffmpeg_utils.probe(args.input)
    start = parse_timestamp(args.start)
    end = parse_timestamp(args.end) if args.end else info["duration"]
    if end <= start:
        raise SystemExit(f"--end ({end}s) must be after --start ({start}s)")

    os.makedirs(os.path.dirname(os.path.abspath(args.output)) or ".", exist_ok=True)
    scratch_dir = os.path.join(os.path.dirname(os.path.abspath(args.output)) or ".", ".render_tmp")
    os.makedirs(scratch_dir, exist_ok=True)

    ass_path = f"{args.output}.ass"
    words_path = f"{args.output}.words.json"

    if args.no_captions:
        # still need an (empty) ass file since the render filter chain always burns subtitles
        open(ass_path, "w").write("[Script Info]\nPlayResX: %d\nPlayResY: %d\n\n[Events]\n" % (args.width, args.height))
    else:
        audio_path = os.path.join(scratch_dir, "clip_audio.wav")
        print(f"extracting audio window {start}-{end}s...", file=sys.stderr)
        ffmpeg_utils.extract_audio(args.input, audio_path, start=start, end=end)

        print(f"transcribing with whisper model '{args.whisper_model}'...", file=sys.stderr)
        words = transcribe.transcribe_words(audio_path, args.whisper_model)

        emphasize_set = {w.strip().lower() for w in args.emphasize.split(",") if w.strip()}
        if emphasize_set:
            for w in words:
                if w["word"].strip(".,!?'\"").lower() in emphasize_set:
                    w["emphasize"] = True

        with open(words_path, "w") as f:
            json.dump(words, f, indent=2)

        ass_text = captions.words_to_ass(words, args.caption_style, args.width, args.height)
        with open(ass_path, "w") as f:
            f.write(ass_text)

    print("rendering final clip...", file=sys.stderr)
    ffmpeg_utils.render(
        args.input, args.output, start, end, ass_path,
        hook_text=args.hook, hook_duration=args.hook_duration,
        reframe_mode=args.reframe, out_w=args.width, out_h=args.height,
    )
    print(f"done: {args.output}", file=sys.stderr)


if __name__ == "__main__":
    main()
