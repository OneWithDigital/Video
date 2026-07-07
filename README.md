# Video

Local pipeline for turning long-form footage into hook-optimized, captioned,
vertical clips for TikTok / Instagram Reels / YouTube Shorts — plus a Claude
Code skill that ties it to Google Drive (source footage), Canva (thumbnails),
and Blotato (scheduling, cross-posting, analytics).

## What's here

- `scripts/render.py` — cut a clip, transcribe it, burn in animated
  captions and a hook-text overlay, reframe to 9:16 (or other aspect
  ratios), all in one ffmpeg pass.
- `lib/` — the pieces: `transcribe.py` (faster-whisper word timestamps),
  `captions.py` (word JSON → `.ass` subtitles, two styles), `ffmpeg_utils.py`
  (reframe filters, hook overlay, final render).
- `.claude/skills/social-video-pipeline/SKILL.md` — the workflow Claude
  follows: pull footage → render → generate a Canva thumbnail → publish via
  Blotato. Ask Claude to "edit this for TikTok/Reels/Shorts" and it'll run
  this pipeline.
- `.claude/hooks/session-start.sh` — installs `ffmpeg` and `faster-whisper`
  automatically at the start of Claude Code web sessions.

## Quick start

```bash
pip3 install -r requirements.txt   # faster-whisper
apt-get install -y ffmpeg          # if not already installed

python3 scripts/render.py \
  --input path/to/source.mp4 \
  --output output/clip1.mp4 \
  --start 00:01:12 --end 00:01:42 \
  --hook "NOBODY TELLS YOU THIS" \
  --caption-style tiktok_bold \
  --reframe crop \
  --emphasize "nobody,secret,never"
```

See `.claude/skills/social-video-pipeline/SKILL.md` for the full flag
reference, caption-style-by-platform guidance, and the Canva/Blotato
publishing steps.

## Note on network access

The first transcription in a fresh environment downloads a small
faster-whisper model from Hugging Face. If that environment's egress policy
blocks `huggingface.co`, transcription will fail until access is allowed —
everything else (reframing, hook overlay, rendering from a hand-supplied
transcript) works offline.
