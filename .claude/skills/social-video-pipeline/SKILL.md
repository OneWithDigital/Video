---
name: social-video-pipeline
description: Turn raw/long-form footage into a hook-optimized, captioned, vertical clip for TikTok/Reels/YouTube Shorts, then publish it. Use when the user wants to edit a video for social media, add viral-style hooks/captions/overlays, pull source footage from Google Drive, make a thumbnail in Canva, or post/schedule via Blotato.
---

# Social Video Pipeline

End-to-end workflow for turning a long video into a short, platform-native
vertical clip and publishing it. Editing (cuts, captions, reframing, hook
overlay) happens locally via ffmpeg + faster-whisper in `scripts/render.py`.
Canva and Blotato are used through their MCP tools directly in this
session — nothing in this repo calls their APIs with keys.

## Pipeline

1. **Get source footage.** If it's on Google Drive, use
   `mcp__Google_Drive__search_files` / `download_file_content` to pull the
   raw file into a local scratch path (e.g. `scratch/source.mp4`). If the
   user already dropped a file into the session, use it directly.

2. **Pick the clip window and hook.** Decide (or ask the user for) a
   `--start`/`--end` in the source video, and write a short (≤8 word) hook
   line — see "Writing hooks" below. If you don't know the clip boundaries
   yet, transcribe the full source first (`lib/transcribe.py`) and read the
   transcript to find the strongest moment.

3. **Render.** Run `scripts/render.py` (see reference below). This cuts the
   window, transcribes it, burns in animated captions plus the hook overlay,
   and reframes to the target aspect ratio, in one pass.

4. **Review a frame.** Before publishing, pull a couple of frames with
   ffmpeg (`ffmpeg -y -ss <t> -i out.mp4 -frames:v 1 -update 1 frame.png`)
   and look at them (Read tool supports images) to confirm the hook isn't
   clipped and captions land in a safe zone. Iterate on `--emphasize` /
   `--hook` if needed — re-running is cheap, it re-transcribes only the cut
   window, not the whole source.

5. **Thumbnail/cover (Canva).** Generate a cover frame with
   `mcp__Canva__generate-design` (design_type `youtube_thumbnail` for
   YouTube, `instagram_post` or `your_story` for IG/Reels covers) using a
   query describing the hook/topic. Export it with
   `mcp__Canva__export-design` (check `get-export-formats` first) to get a
   downloadable image URL. If the user has a brand kit, ask before using
   `generate-design`'s `brand_kit_id`, or use
   `mcp__Canva__search-brand-templates` +
   `mcp__Canva__create-design-from-brand-template` for an on-brand template
   instead.

6. **Publish (Blotato).**
   - `mcp__Blotato__blotato_list_accounts` first — always, to get the right
     `accountId` and see platform-specific required fields (e.g. TikTok
     needs `privacyLevel`, YouTube needs `title`/`privacyStatus`, Facebook
     needs a `pageId`).
   - The rendered clip is a local file, so upload it:
     `mcp__Blotato__blotato_create_presigned_upload_url` → `curl -X PUT
     "<presignedUrl>" --data-binary "@output/clip.mp4"` → use the returned
     `publicUrl` as `mediaUrls: [publicUrl]`.
   - `mcp__Blotato__blotato_create_post` per platform (call it once per
     target account — a TikTok post and an IG post are separate calls).
     Pass `scheduledTime` (ISO 8601) if the user wants it scheduled instead
     of posted immediately.
   - Later, check performance with `blotato_get_post_analytics` /
     `blotato_list_top_posts`.

Always confirm with the user before actually publishing/scheduling — that's
a visible, hard-to-reverse action. Rendering and thumbnail generation are
safe to do without asking.

## render.py reference

```
python3 scripts/render.py \
  --input scratch/source.mp4 \
  --output output/clip1.mp4 \
  --start 00:01:12 --end 00:01:42 \
  --hook "NOBODY TELLS YOU THIS" \
  --caption-style tiktok_bold \
  --reframe crop \
  --emphasize "nobody,secret,never"
```

| Flag | Values | Notes |
|---|---|---|
| `--caption-style` | `tiktok_bold` (default), `clean` | One-big-word punch captions vs. calmer grouped-phrase subtitles. See platform guidance below. |
| `--reframe` | `crop` (default), `pad`, `blur-pad` | `crop` center-crops landscape source to fill 9:16 (best for talking-head). `blur-pad` keeps the full frame with a blurred fill (best when you can't lose the edges of the shot). `pad` letterboxes on black. |
| `--hook` | text | Burned in for `--hook-duration` seconds (default 1.5s), auto-wraps to fit the frame. Omit for no hook overlay. |
| `--emphasize` | comma list | Words to accent-color in `tiktok_bold` style — pick the words that carry the pattern-interrupt (numbers, "never", "secret", the payoff word). |
| `--width`/`--height` | default 1080x1920 | Change for other aspect ratios if needed. |
| `--no-captions` | flag | Skip transcription/captioning entirely (hook overlay still burns in if `--hook` given). |

Word timestamps are written to `<output>.words.json` — you can hand-edit
`"emphasize": true/false` per word and re-run just the caption+render step
if you want finer control than the `--emphasize` word-list gives you.

## Writing hooks (what actually works, mid-2026)

- The hook has to land in the **first 1–1.5 seconds**, not 3 — text-on-screen
  plus a visual pattern interrupt (this pipeline's hook overlay + a hard cut
  into the clip) outperforms voice-only hooks.
- Keep it to 4–8 words. Longer wraps to 2-3 lines automatically but a short
  punchy line reads faster.
- Native pacing beats polish — don't over-produce. A slightly rough, "made
  by a creator not a brand" cut currently outperforms heavily produced
  edits platform-wide.

## Caption style by platform

- **TikTok**: `tiktok_bold`, 15-30s clips. Busy/bold captions are the norm here.
- **YouTube Shorts**: `tiktok_bold` or `clean`, 60-90s is currently
  outperforming ultra-short clips on Shorts specifically.
- **Instagram Reels**: `clean` — Reels audiences respond better to
  cleaner, less cluttered captions than TikTok's style. 30-60s.
- Always vertical (9:16). Keep captions out of the top ~12% and bottom ~15%
  of frame — that's where platform UI (captions bar, icons) usually sits;
  the default caption placement in this pipeline already respects that.

## Known limitation: first-run model download

`lib/transcribe.py` downloads a faster-whisper model from Hugging Face on
first use in a given environment. If that environment's network policy
blocks `huggingface.co` (some sandboxed sessions do — check
`curl -sS "$HTTPS_PROXY/__agentproxy/status"` if transcription fails with a
proxy/403 error), transcription won't work until egress to that host is
allowed. Reframing, hook overlays, and captioning from a hand-supplied
`words.json` all work with zero network access — only the automatic
speech-to-text step needs it.

## File map

- `scripts/render.py` — CLI entrypoint, orchestrates the whole render.
- `lib/transcribe.py` — faster-whisper word-level transcription.
- `lib/captions.py` — word JSON → `.ass` subtitle file (`tiktok_bold` / `clean`).
- `lib/ffmpeg_utils.py` — reframe filters, hook drawtext overlay, final render.
- `.claude/hooks/session-start.sh` — installs ffmpeg + faster-whisper on session start (web sessions only).
