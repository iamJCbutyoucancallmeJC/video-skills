# video-skills

In November 2026 I set out to post a video a day on YouTube and TikTok. I never opened a video editor. I shot on my phone or at my desk, and Claude Code did the rest with the tools in this repo: the cut, the captions, the levels, the end card, the title and caption, a check before posting, and the post itself.

The tools were the easy part. The rules were the hard part: never cut inside a word, captions on every file, a package and a cold read before any question about posting, an approval that locks the file. Each of those is in the runbook because a video went out without it once.

Claude wrote all of this code, in sessions with me, one problem at a time. I am publishing it as it ran. It is a record of a working setup for one person, not a product. Names, clients and private paths are taken out. Nothing else is cleaned up.

## Two ways to use this

**You make videos and want a setup like this.** Do not run this code. Paste [PROMPT.md](PROMPT.md) into Claude Code in an empty folder. It asks you what it needs, builds your version in stages, and reads this repo for how each step was solved. This is the way most people should use it.

**You build with agents and want to see how it was done.** Read on. The parts that travel furthest, video or not:

- `engine/cutedge.py` and `engine/align.py`: Whisper's word times run early, so every cut is placed and then checked against the audio itself. The closest thing here to a piece you can lift as is.
- `briefs/adversary-brief.md`: the agent that made the video likes the video, so a fresh agent reads the title, caption and cover cold and answers ship or do not ship.
- `engine/gate.py`: an approval is recorded against the file's hash. If one byte changes after the yes, it needs a new yes.

## What it does

- A rough cut with captions from a voice memo or a phone clip, with no editor opened.
- Cuts that never clip the end of a word, and ums taken out unless the word next to them would be touched.
- Captions checked against a second transcription of the finished file.
- One loudness and one end bumper on every video.
- Three titles, a caption per platform and a cover proposed, then read cold by a second agent.
- Posting to YouTube and TikTok, and YouTube covers, titles and comment replies.

Not here: the index of old phone footage I cut most videos from, the idea menu, the review page and the ledger. The prompt covers the footage index; your Claude builds it for your folders.

## What is here

**`skill/`** The Claude skill and the one-page runbook it loads. This is the order of work for any video, from "the footage is in" to "scheduled". Start here if you want to see how the month ran. It is written to Claude about me, with my rulings and their dates left in, so read it as a record, not as instructions for you.

**`agents/`** Two subagent definitions. `video-maker` cuts, renders, runs the gate and writes the post package. `video-reader` reports how the videos did. Neither one posts.

**`briefs/`** The briefs handed to the writer of the title and caption, and to the adversarial reviewer who reads the package cold before I see it.

**`engine/`** The Python, built on ffmpeg and whisper.

| File | What it does |
|---|---|
| `shorts.py` | Long recording to short vertical clips. A cut is a small data file of time ranges or phrases, so a recut is an edit and a re-run. |
| `media.py` | The one place a media path becomes a file. Media lives outside the repo. |
| `align.py` | Word times measured from the audio with a wav2vec2 model, because whisper's own word times run early. |
| `cutedge.py` | Where a cut may land. Moves every cut edge off a spoken word and audits a finished render. |
| `detick.py` | Removes a periodic camera tick from a recording's audio. |
| `caption.py` | Captions on a finished file that was joined from several takes. |
| `day.py` | One command from a phone clip to a finished video: trim, fit the frame, set loudness, add the end bumper. |
| `piece.py` | A video assembled from several clips, a voice memo over picture, a card. The cut is a file of beats. |
| `assemble.py` | Stitches rendered clips into a longer essay with chapter cards and narration. |
| `gate.py` | The check between a rendered file and a post. Measures the exact file, records its hash, and refuses a file that changed after approval. |
| `package.py` | The post package (title, caption, description, cover) and the reviewer's verdict on it, as a record the gate reads. |
| `post.py` | Posts a finished file to YouTube and TikTok through Buffer. |
| `yt_write.py` | Write access to a YouTube channel: covers, titles, descriptions, comments. |
| `bumper.py` | Renders the animated end bumper to an mp4 with headless Chromium. |

**`bumper/`** The end bumper's page and notes.

## What you need to run any of it

Python 3, ffmpeg, whisper, and for some scripts torchaudio and Playwright. Keys are read from files under `~/.config/shorts/` and are never in the code. Posting needs your own Buffer account and your own Google OAuth client.

Some scripts call others that are not published here (the idea menu, the phone-clip scanner, the review page, the ledger). Where that happens the step is marked.

JC Cangilla, December 2026
