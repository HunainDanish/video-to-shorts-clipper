# Long video to Shorts clipper

![cover](assets/cover.png)

Turn a long video (podcast, interview, stream, webinar, lecture, YouTube video) into vertical 9:16 Shorts, Reels and TikToks - transcribe it, find the moments most likely to hold viewers, cut each into a 1080x1920 MP4 with bold word-by-word captions and an on-screen hook title, and write the post title, caption and hashtags for each. Runs locally with FFmpeg and Whisper, no watermark, no upload. Use when the user wants clips, shorts or reels from a longer video.

An agent skill in the open **SKILL.md** format. It works with Claude Code, Codex CLI, Cursor, Gemini CLI, VS Code Copilot and other agents that load skills.

## Install

**Claude Code** (personal skills folder):

```bash
git clone https://github.com/HunainDanish/video-to-shorts-clipper.git ~/.claude/skills/video-to-shorts-clipper
```

Windows (PowerShell):

```powershell
git clone https://github.com/HunainDanish/video-to-shorts-clipper.git "$env:USERPROFILE\.claude\skills\video-to-shorts-clipper"
```

Other agents: copy this folder into the agent's skills directory. Then just ask your agent for the task; it loads the skill when it fits.

Also on the Agensi marketplace: https://www.agensi.io/creators/hunain-danish

## What's inside

- `SKILL.md` - the instructions your agent follows
- `scripts/clip.py` - transcribe (faster-whisper), validate a clip list, cut 1080x1920 clips with word-by-word captions and a hook title (FFmpeg)

## Author

Hunain Danish - Full-stack & AI engineer. [LinkedIn](https://www.linkedin.com/in/hunaindanish) · [Portfolio](https://hunain-danish.vercel.app)

## License

MIT
