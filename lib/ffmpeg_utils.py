"""ffmpeg helpers: probe, vertical reframe, hook-text overlay, final burn-in render."""
import json
import re
import subprocess

HOOK_FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"


def run(cmd):
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(f"command failed: {' '.join(cmd)}\n{result.stderr[-4000:]}")
    return result


def probe(path):
    out = run([
        "ffprobe", "-v", "error", "-select_streams", "v:0",
        "-show_entries", "stream=width,height,duration",
        "-show_entries", "format=duration",
        "-of", "json", path,
    ]).stdout
    data = json.loads(out)
    stream = data["streams"][0]
    duration = float(stream.get("duration") or data["format"]["duration"])
    return {"width": int(stream["width"]), "height": int(stream["height"]), "duration": duration}


def _escape_drawtext(text):
    text = text.replace("\\", "\\\\").replace(":", "\\:").replace("'", "’").replace("%", "\\%")
    return text


def _escape_filter_path(path):
    return path.replace("\\", "\\\\").replace(":", "\\:").replace("'", "\\'")


def _wrap_hook_text(text, out_w, fontsize, max_lines=3):
    avg_char_w = fontsize * 0.58
    max_chars = max(int((out_w * 0.85) / avg_char_w), 6)
    words = text.split()
    lines, current, current_len = [], [], 0
    for w in words:
        add_len = len(w) + (1 if current else 0)
        if current and current_len + add_len > max_chars:
            lines.append(" ".join(current))
            current, current_len = [w], len(w)
        else:
            current.append(w)
            current_len += add_len
    if current:
        lines.append(" ".join(current))
    return "\n".join(lines[:max_lines])


def reframe_filter(mode, out_w, out_h):
    if mode == "crop":
        return f"scale={out_w}:{out_h}:force_original_aspect_ratio=increase,crop={out_w}:{out_h}"
    if mode == "pad":
        return (
            f"scale={out_w}:{out_h}:force_original_aspect_ratio=decrease,"
            f"pad={out_w}:{out_h}:(ow-iw)/2:(oh-ih)/2:color=black"
        )
    raise ValueError(f"unknown reframe mode: {mode} (use 'crop' or 'blur-pad')")


def build_filter_chain(mode, out_w, out_h, ass_path, hook_text, hook_duration):
    subs = f"subtitles='{_escape_filter_path(ass_path)}'"
    hook = ""
    if hook_text:
        fontsize = int(out_h * 0.048)
        wrapped = _wrap_hook_text(hook_text, out_w, fontsize)
        hook = (
            f",drawtext=fontfile='{HOOK_FONT}':text='{_escape_drawtext(wrapped)}':"
            f"fontcolor=white:fontsize={fontsize}:box=1:boxcolor=black@0.55:boxborderw=22:"
            f"x=(w-text_w)/2:y=h*0.10:line_spacing=8:enable='between(t,0,{hook_duration})'"
        )

    if mode == "blur-pad":
        return (
            f"split=2[bg][fg];"
            f"[bg]scale={out_w}:{out_h}:force_original_aspect_ratio=increase,"
            f"crop={out_w}:{out_h},gblur=sigma=25[bgblur];"
            f"[fg]scale={out_w}:{out_h}:force_original_aspect_ratio=decrease[fgs];"
            f"[bgblur][fgs]overlay=(W-w)/2:(H-h)/2,{subs}{hook}"
        )

    return f"{reframe_filter(mode, out_w, out_h)},{subs}{hook}"


def render(input_path, output_path, start, end, ass_path, hook_text=None, hook_duration=1.5,
           reframe_mode="crop", out_w=1080, out_h=1920):
    duration = end - start
    vf = build_filter_chain(reframe_mode, out_w, out_h, ass_path, hook_text, hook_duration)
    filter_flag = "-filter_complex" if reframe_mode == "blur-pad" else "-vf"

    cmd = [
        "ffmpeg", "-y",
        "-ss", str(start), "-i", input_path, "-t", str(duration),
        filter_flag, vf,
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
        "-c:a", "aac", "-b:a", "160k",
        "-movflags", "+faststart",
        output_path,
    ]
    run(cmd)
    return output_path


def extract_audio(input_path, output_path, start=None, end=None):
    cmd = ["ffmpeg", "-y"]
    if start is not None:
        cmd += ["-ss", str(start)]
    cmd += ["-i", input_path]
    if end is not None and start is not None:
        cmd += ["-t", str(end - start)]
    cmd += ["-vn", "-ac", "1", "-ar", "16000", output_path]
    run(cmd)
    return output_path
