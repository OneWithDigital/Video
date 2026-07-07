"""Build an .ass subtitle file from word-level timestamps.

Two styles:
  tiktok_bold - one big word on screen at a time, pop-scale animation,
                accent color on words marked "emphasize": true. Matches the
                single-word-punch caption style dominant on TikTok/Shorts.
  clean       - phrase-grouped, smaller, bottom-third subtitles with a soft
                fade. Matches the calmer caption style that performs better
                on Reels/YouTube.
"""
import json
import sys

FONT_NAME = "DejaVu Sans"
ACCENT_COLOR = "&H0000FFFF&"   # ASS is &HBBGGRR& -> bright yellow
WHITE = "&H00FFFFFF&"
BLACK = "&H00000000&"

HEADER_TEMPLATE = """[Script Info]
ScriptType: v4.00+
PlayResX: {res_x}
PlayResY: {res_y}
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
{styles}

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""


def _ts(seconds):
    if seconds < 0:
        seconds = 0
    h = int(seconds // 3600)
    m = int((seconds % 3600) // 60)
    s = seconds % 60
    return f"{h:d}:{m:02d}:{s:05.2f}"


def _escape(text):
    return text.replace("\\", "\\\\").replace("{", "(").replace("}", ")").replace("\n", "\\N")


def _tiktok_bold(words, res_x, res_y):
    fontsize = int(res_y * 0.062)
    margin_v = int(res_y * 0.30)
    style = (
        f"Style: TikTok,{FONT_NAME},{fontsize},{WHITE},{WHITE},{BLACK},{BLACK},"
        f"-1,0,0,0,100,100,0,0,1,7,0,2,60,60,{margin_v},1"
    )
    lines = []
    for w in words:
        start, end = w["start"], w["end"]
        if end <= start:
            end = start + 0.15
        text = _escape(w["word"].upper())
        color_tag = f"\\c{ACCENT_COLOR}" if w.get("emphasize") else ""
        override = f"{{\\fad(30,30)\\t(0,80,\\fscx114\\fscy114)\\t(80,160,\\fscx100\\fscy100){color_tag}}}"
        lines.append(f"Dialogue: 0,{_ts(start)},{_ts(end)},TikTok,,0,0,0,,{override}{text}")
    return HEADER_TEMPLATE.format(res_x=res_x, res_y=res_y, styles=style) + "\n".join(lines) + "\n"


def _group_phrases(words, max_chars=42, max_dur=2.3):
    groups = []
    current = []
    cur_start = None
    for w in words:
        if not current:
            cur_start = w["start"]
        current.append(w)
        text_len = sum(len(x["word"]) + 1 for x in current)
        dur = w["end"] - cur_start
        ends_sentence = w["word"].rstrip()[-1:] in ".!?"
        if text_len >= max_chars or dur >= max_dur or ends_sentence:
            groups.append(current)
            current = []
    if current:
        groups.append(current)
    return groups


def _clean(words, res_x, res_y):
    fontsize = int(res_y * 0.034)
    margin_v = int(res_y * 0.13)
    style = (
        f"Style: Clean,{FONT_NAME},{fontsize},{WHITE},{WHITE},{BLACK},{BLACK},"
        f"-1,0,0,0,100,100,0,0,1,3,1,2,80,80,{margin_v},1"
    )
    lines = []
    for group in _group_phrases(words):
        start, end = group[0]["start"], group[-1]["end"]
        text = _escape(" ".join(w["word"] for w in group))
        lines.append(f"Dialogue: 0,{_ts(start)},{_ts(end)},Clean,,0,0,0,,{{\\fad(80,80)}}{text}")
    return HEADER_TEMPLATE.format(res_x=res_x, res_y=res_y, styles=style) + "\n".join(lines) + "\n"


def words_to_ass(words, style, res_x=1080, res_y=1920):
    if style == "tiktok_bold":
        return _tiktok_bold(words, res_x, res_y)
    if style == "clean":
        return _clean(words, res_x, res_y)
    raise ValueError(f"unknown caption style: {style}")


if __name__ == "__main__":
    if len(sys.argv) < 4:
        print("usage: captions.py <words.json> <tiktok_bold|clean> <out.ass> [res_x res_y]", file=sys.stderr)
        sys.exit(1)
    words_path, style, out_path = sys.argv[1:4]
    res_x = int(sys.argv[4]) if len(sys.argv) > 4 else 1080
    res_y = int(sys.argv[5]) if len(sys.argv) > 5 else 1920
    with open(words_path) as f:
        words = json.load(f)
    ass = words_to_ass(words, style, res_x, res_y)
    with open(out_path, "w") as f:
        f.write(ass)
    print(f"wrote {out_path}", file=sys.stderr)
