---
name: video-to-shorts-clipper
description: Turn a long video (podcast, interview, stream, webinar, lecture, YouTube video) into vertical 9:16 Shorts, Reels and TikToks - transcribe it, find the moments most likely to hold viewers, cut each into a 1080x1920 MP4 with bold word-by-word captions and an on-screen hook title, and write the post title, caption and hashtags for each. Runs locally with FFmpeg and Whisper, no watermark, no upload. Use when the user wants clips, shorts or reels from a longer video.
---

# Long video -> Shorts clipper

One script does the mechanical work (`scripts/clip.py`); you do the editorial work: **picking the
moments**. That choice decides whether the clips get views, so spend your effort there.

Setup: FFmpeg on PATH, Python 3.9+, `pip install faster-whisper numpy` (for transcription).
Only use videos the user owns or has the rights to clip.

## 1. Transcribe

```
python scripts/clip.py transcribe video.mp4 --model small [--language en]
```
Writes `transcript.txt` (timestamped lines for you to read), `transcript.srt` and `words.json` (word
timings for captions). `small` is a good default on CPU; `medium`/`large-v3` for Urdu/Hindi or noisy
audio; `base` for a quick draft. If the user already has an SRT, skip this and use `--srt` later.

## 2. Pick the moments (the important part)

Read the whole `transcript.txt`. Ask how many clips they want (default 5) and for which platform.
Choose moments that **stand alone** - a viewer with no context must get it. Score each candidate 1-5 on:

1. **Hook in the first 2 seconds**: a bold claim, a number, a question, conflict, "nobody tells you...".
   Start the clip *on* that sentence, not on "so, um, anyway".
2. **One complete idea** with a payoff (answer, punchline, result, twist) before the end.
3. **Emotion or surprise**: strong opinion, funny line, story turn, useful number.
4. **No dependency** on earlier context, slides or names never introduced.
5. **Length**: 20-45 s is the sweet spot; up to 60 s for a strong story. Over 60 s only if it holds.

Rules: cut at sentence boundaries (use the timestamps; start ~0.2 s before the first word and end
~0.4 s after the last); never splice sentences from different places to change their meaning; no
overlapping clips unless asked. Show the user a table (rank, start-end, length, hook line, why it
works) and let them approve before cutting.

Write `clips.json`:
```json
[{"start": "00:12:04.2", "end": "00:12:41.0", "title": "Nobody checks this one number", "x_offset": 0}]
```
`title` is the on-screen hook (aim for under ~40 characters, never clickbait the clip does not pay off).

```
python scripts/clip.py check clips.json
```

## 3. Cut

```
python scripts/clip.py cut video.mp4 clips.json --words words.json --outdir shorts
```
- `--layout auto` (default): landscape video -> `blur` (full frame over a blurred fill, nothing cut
  off); near-vertical -> `crop`. Use `--layout crop` for a single talking head filling the screen, and
  `x_offset` per clip (-1 left ... 1 right) if the speaker is off-centre.
- Captions: 3 words at a time, uppercase, the word being spoken highlighted (`--highlight "#FFE600"`).
  Change with `--words-per-line`, `--font`, `--font-size`, `--no-upper`, `--no-karaoke`,
  `--caption-margin` (distance from the bottom; keep clear of the platform's buttons).
- `--title-secs 3` shows the hook title only for the first 3 seconds; `--no-title` hides it.
- Audio is normalised to -14 LUFS (platform loudness). `--keep-ass` keeps editable caption files.

Each clip also gets a preview `.jpg`. Open one or two and check: captions readable, not covering a
face, speaker framed. Fix and re-run that clip if needed.

## 4. Post copy

For each clip write: a title (under 100 characters, YouTube Shorts), a caption (first line = the hook,
1-2 lines more, a question to drive comments), 3-5 relevant hashtags (no #fyp spam), and the best
frame time for a cover. Check captions for whisper mistakes on names and numbers before posting.

## 5. Deliver

List the clips (file, length, hook) and the post copy in `shorts/posts.md`. Remind the user to watch
each clip once before posting - automatic captions can mishear words.
