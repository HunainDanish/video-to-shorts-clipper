"""Long video -> vertical Shorts/Reels/TikToks with word-by-word captions.

  transcribe  video.mp4                 -> transcript.srt, words.json, transcript.txt (timestamped, for picking clips)
  check       clips.json                -> validates the clip list
  cut         video.mp4 clips.json      -> one 1080x1920 MP4 per clip, captions burned in

Needs: FFmpeg on PATH. transcribe also needs: pip install faster-whisper
clips.json: [{"start": "00:01:23.4", "end": "00:02:05", "title": "Hook line on screen", "name": "optional-slug"}]
"""
import argparse
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

W, H = 1080, 1920


# ---------- time helpers ----------
def to_sec(t):
    if isinstance(t, (int, float)):
        return float(t)
    t = str(t).strip().replace(",", ".")
    parts = [float(p) for p in t.split(":")]
    s = 0.0
    for p in parts:
        s = s * 60 + p
    return s


def srt_time(s):
    ms = round(s * 1000)
    h, ms = divmod(ms, 3600000)
    m, ms = divmod(ms, 60000)
    sec, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{sec:02d},{ms:03d}"


def ass_time(s):
    cs = round(max(s, 0) * 100)
    h, cs = divmod(cs, 360000)
    m, cs = divmod(cs, 6000)
    sec, cs = divmod(cs, 100)
    return f"{h}:{m:02d}:{sec:02d}.{cs:02d}"


def hms(s):
    s = int(s)
    return f"{s // 3600:02d}:{s % 3600 // 60:02d}:{s % 60:02d}"


def need_ffmpeg():
    if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
        sys.exit("FFmpeg not found. Install it (winget install Gyan.FFmpeg / brew install ffmpeg / apt install ffmpeg).")


def probe(video):
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                          "stream=width,height:format=duration", "-of", "json", str(video)],
                         capture_output=True, text=True, check=True).stdout
    j = json.loads(out)
    st = j["streams"][0]
    return st["width"], st["height"], float(j["format"]["duration"])


# ---------- transcripts ----------
def read_srt(path):
    text = Path(path).read_text(encoding="utf-8-sig")
    cues = []
    for block in re.split(r"\n\s*\n", text.strip()):
        lines = [l for l in block.splitlines() if l.strip()]
        for i, l in enumerate(lines):
            m = re.match(r"(\S+)\s*-->\s*(\S+)", l)
            if m:
                body = " ".join(lines[i + 1:])
                body = re.sub(r"<[^>]+>", "", body).strip()
                if body:
                    cues.append((to_sec(m.group(1)), to_sec(m.group(2)), body))
                break
    return cues


def words_from_cues(cues):
    """Spread each cue's words evenly over its time (used when there is no words.json)."""
    words = []
    for s, e, body in cues:
        toks = body.split()
        if not toks:
            continue
        weights = [len(t) + 2 for t in toks]
        total = sum(weights)
        t = s
        for tok, w in zip(toks, weights):
            d = (e - s) * w / total
            words.append({"start": t, "end": t + d, "word": tok})
            t += d
    return words


def cmd_transcribe(a):
    need_ffmpeg()
    try:
        from faster_whisper import WhisperModel
    except ImportError:
        sys.exit("pip install faster-whisper   (or give an existing .srt to `cut --srt`)")
    out = Path(a.outdir)
    out.mkdir(parents=True, exist_ok=True)
    print(f"loading whisper '{a.model}' ...")
    model = WhisperModel(a.model, device="auto", compute_type="auto")
    # decode with FFmpeg (avoids PyAV version clashes) -> 16 kHz mono float32
    import numpy as np
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(a.video), "-vn", "-ac", "1", "-ar", "16000",
                          "-f", "f32le", "-"], capture_output=True, check=True).stdout
    audio = np.frombuffer(raw, dtype=np.float32)
    if audio.size == 0:
        sys.exit("No audio track found in the video")
    segs, info = model.transcribe(audio, language=a.language, word_timestamps=True, vad_filter=True)
    print(f"language: {info.language} ({info.language_probability:.0%}), duration {hms(info.duration)}")
    srt, txt, words = [], [], []
    for i, sg in enumerate(segs, 1):
        srt.append(f"{i}\n{srt_time(sg.start)} --> {srt_time(sg.end)}\n{sg.text.strip()}\n")
        txt.append(f"[{hms(sg.start)}-{hms(sg.end)}] {sg.text.strip()}")
        for w in sg.words or []:
            words.append({"start": round(w.start, 3), "end": round(w.end, 3), "word": w.word.strip()})
        if i % 20 == 0:
            print(f"  ... {hms(sg.end)}")
    (out / "transcript.srt").write_text("\n".join(srt), encoding="utf-8")
    (out / "transcript.txt").write_text("\n".join(txt) + "\n", encoding="utf-8")
    (out / "words.json").write_text(json.dumps(words, ensure_ascii=False), encoding="utf-8")
    print(f"wrote {out / 'transcript.srt'}, transcript.txt, words.json ({len(words):,} words)")


# ---------- clip list ----------
def load_clips(path, duration=None):
    clips = json.loads(Path(path).read_text(encoding="utf-8"))
    problems, seen = [], set()
    for i, c in enumerate(clips, 1):
        c["s"], c["e"] = to_sec(c["start"]), to_sec(c["end"])
        d = c["e"] - c["s"]
        name = c.get("name") or re.sub(r"[^a-z0-9]+", "-", (c.get("title") or f"clip-{i}").lower()).strip("-")[:50] or f"clip-{i}"
        if name in seen:
            name = f"{name}-{i}"
        seen.add(name)
        c["name"] = f"{i:02d}-{name}"
        tag = f"clip {i} ({c['start']}-{c['end']})"
        if d <= 0:
            problems.append(f"ERROR {tag}: end is before start")
        elif d < 10:
            problems.append(f"WARN  {tag}: {d:.0f}s is very short")
        elif d > 180:
            problems.append(f"ERROR {tag}: {d:.0f}s is over 3 min (YouTube Shorts max; Reels max 3 min)")
        elif d > 90:
            problems.append(f"WARN  {tag}: {d:.0f}s - shorts under 60s usually hold viewers better")
        if duration and c["e"] > duration + 0.5:
            problems.append(f"ERROR {tag}: ends after the video ({hms(duration)})")
        if c.get("title") and len(c["title"]) > 60:
            problems.append(f"WARN  {tag}: on-screen title is {len(c['title'])} chars; keep it under ~40")
    return clips, problems


def cmd_check(a):
    clips, problems = load_clips(a.clips)
    for c in clips:
        print(f"{c['name']:40s} {c['e'] - c['s']:6.1f}s  {c.get('title', '')}")
    print("\n".join(problems) if problems else "OK - all clips look valid")


# ---------- captions ----------
def ass_escape(t):
    return t.replace("\\", "\\\\").replace("{", "(").replace("}", ")")


def build_ass(words, title, dur, style):
    font = style["font"]
    fs = style["size"]
    hi = style["highlight"]
    header = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {W}
PlayResY: {H}
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Cap,{font},{fs},&H00FFFFFF,&H00FFFFFF,&H00000000,&H64000000,-1,0,0,0,100,100,0,0,1,{max(4, fs // 14)},2,2,70,70,{style['margin']},1
Style: Title,{font},{int(fs * 0.8)},&H00FFFFFF,&H00FFFFFF,&H00000000,&HAA000000,-1,0,0,0,100,100,0,0,3,18,0,8,70,70,170,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    ev = []
    if title:
        tdur = dur if style["title_secs"] <= 0 else min(dur, style["title_secs"])
        ev.append(f"Dialogue: 1,{ass_time(0)},{ass_time(tdur)},Title,,0,0,0,,{ass_escape(title)}")
    n = style["words_per_line"]
    groups, cur = [], []
    for w in words:
        cur.append(w)
        ends_sentence = re.search(r"[.!?,]$", w["word"])
        if len(cur) >= n or ends_sentence:
            groups.append(cur)
            cur = []
    if cur:
        groups.append(cur)
    for gi, g in enumerate(groups):
        g_end = g[-1]["end"]
        nxt = groups[gi + 1][0]["start"] if gi + 1 < len(groups) else g_end + 0.3
        g_end = min(max(g_end, g[-1]["start"] + 0.25), nxt) if nxt > g[-1]["start"] else g_end
        toks = [ass_escape(w["word"].upper() if style["upper"] else w["word"]) for w in g]
        for i, w in enumerate(g):
            s = w["start"]
            e = g[i + 1]["start"] if i + 1 < len(g) else g_end
            if e - s < 0.05:
                continue
            text = " ".join(f"{{\\c{hi}}}{t}{{\\c&H00FFFFFF&}}" if j == i else t for j, t in enumerate(toks)) if style["karaoke"] else " ".join(toks)
            ev.append(f"Dialogue: 0,{ass_time(s)},{ass_time(e)},Cap,,0,0,0,,{text}")
    return header + "\n".join(ev) + "\n"


def hex_to_ass(h):
    h = h.lstrip("#")
    return f"&H00{h[4:6]}{h[2:4]}{h[0:2]}&".upper()


# ---------- cutting ----------
def video_filter(layout, sw, sh, x_offset):
    if layout == "crop":
        # fill 9:16 by cropping the sides; x_offset -1..1 moves the window left/right
        return (f"[0:v]scale=-2:{H},crop={W}:{H}:(in_w-{W})/2+({x_offset})*(in_w-{W})/2:0,setsar=1[v0]")
    if layout == "fit":
        return f"[0:v]scale={W}:-2,pad={W}:{H}:(ow-iw)/2:(oh-ih)/2:black,setsar=1[v0]"
    # blur: blurred zoomed copy behind, full frame in the middle
    return (f"[0:v]split=2[bg][fg];[bg]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},"
            f"boxblur=24:2,eq=brightness=-0.08[bgb];[fg]scale={W}:-2[fgs];[bgb][fgs]overlay=0:(H-h)/2,setsar=1[v0]")


def cmd_cut(a):
    need_ffmpeg()
    sw, sh, dur = probe(a.video)
    clips, problems = load_clips(a.clips, dur)
    errs = [p for p in problems if p.startswith("ERROR")]
    for p in problems:
        print(p)
    if errs:
        sys.exit("Fix the errors in clips.json first")
    words_all = None
    if a.words:
        words_all = json.loads(Path(a.words).read_text(encoding="utf-8"))
    elif a.srt:
        words_all = words_from_cues(read_srt(a.srt))
    elif a.captions:
        print("NOTE: no --words/--srt given: clips will have no captions (run `transcribe` first)")
    layout = a.layout
    if layout == "auto":
        layout = "crop" if sw / sh < 1.2 else "blur"
    outdir = Path(a.outdir)
    outdir.mkdir(parents=True, exist_ok=True)
    style = dict(font=a.font, size=a.font_size, highlight=hex_to_ass(a.highlight), margin=a.caption_margin,
                 words_per_line=a.words_per_line, upper=not a.no_upper, karaoke=not a.no_karaoke,
                 title_secs=a.title_secs)
    for c in clips:
        s, e = c["s"], c["e"]
        d = e - s
        clip_words = []
        if words_all and a.captions:
            for w in words_all:
                if w["end"] > s and w["start"] < e and w["word"].strip():
                    clip_words.append({"start": max(w["start"], s) - s, "end": min(w["end"], e) - s, "word": w["word"].strip()})
        ass_name = f"{c['name']}.ass"
        (outdir / ass_name).write_text(build_ass(clip_words, c.get("title") if not a.no_title else None, d, style), encoding="utf-8")
        vf = video_filter(layout, sw, sh, c.get("x_offset", a.x_offset)) + f";[v0]ass={ass_name}[v]"
        out = f"{c['name']}.mp4"
        cmd = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-ss", f"{s:.3f}", "-to", f"{e:.3f}",
               "-i", str(Path(a.video).resolve()), "-filter_complex", vf, "-map", "[v]", "-map", "0:a?",
               "-r", "30", "-c:v", "libx264", "-preset", a.preset, "-crf", str(a.crf), "-pix_fmt", "yuv420p",
               "-c:a", "aac", "-b:a", "160k", "-ar", "48000", "-af", "loudnorm=I=-14:TP=-1.5:LRA=11",
               "-movflags", "+faststart", out]
        print(f"cutting {out}  {d:.1f}s  layout={layout}  {len(clip_words)} caption words")
        r = subprocess.run(cmd, cwd=outdir, capture_output=True, text=True)
        if r.returncode != 0:
            print(r.stderr[-1500:])
            sys.exit(f"ffmpeg failed on {out}")
        if not a.keep_ass:
            (outdir / ass_name).unlink()
        frame = outdir / f"{c['name']}.jpg"
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{min(d / 2, d - 0.1):.2f}", "-i", out,
                        "-frames:v", "1", "-q:v", "3", frame.name], cwd=outdir)
    print(f"done: {len(clips)} clip(s) in {outdir}/ (a preview .jpg next to each)")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("transcribe"); p.set_defaults(fn=cmd_transcribe)
    p.add_argument("video"); p.add_argument("--model", default="small", help="tiny/base/small/medium/large-v3")
    p.add_argument("--language", help="e.g. en, ur, hi (auto if left out)"); p.add_argument("--outdir", default=".")
    p = sub.add_parser("check"); p.set_defaults(fn=cmd_check); p.add_argument("clips")
    p = sub.add_parser("cut"); p.set_defaults(fn=cmd_cut)
    p.add_argument("video"); p.add_argument("clips")
    p.add_argument("--words", help="words.json from transcribe (best timing)"); p.add_argument("--srt", help="or any .srt")
    p.add_argument("--outdir", default="shorts")
    p.add_argument("--layout", choices=["auto", "blur", "crop", "fit"], default="auto",
                   help="blur: full frame over a blurred fill (default for landscape); crop: fill the screen (talking head)")
    p.add_argument("--x-offset", type=float, default=0.0, help="crop window: -1 left .. 1 right")
    p.add_argument("--no-captions", dest="captions", action="store_false")
    p.add_argument("--no-title", action="store_true"); p.add_argument("--title-secs", type=float, default=0, help="0 = whole clip")
    p.add_argument("--font", default="Arial"); p.add_argument("--font-size", type=int, default=84)
    p.add_argument("--highlight", default="#FFE600", help="colour of the word being spoken")
    p.add_argument("--words-per-line", type=int, default=3); p.add_argument("--caption-margin", type=int, default=520)
    p.add_argument("--no-upper", action="store_true"); p.add_argument("--no-karaoke", action="store_true")
    p.add_argument("--crf", type=int, default=20); p.add_argument("--preset", default="veryfast")
    p.add_argument("--keep-ass", action="store_true", help="keep the caption files to edit them")
    a = ap.parse_args()
    a.fn(a)


if __name__ == "__main__":
    main()
