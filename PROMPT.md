# The prompt

Paste everything in the block below into Claude Code, in an empty folder where you want the setup to live. It will ask you what it needs before it builds anything, and it builds in stages, asking before each one.

You need Claude Code on a paid Claude plan, a Mac or Linux computer, Python 3 and ffmpeg. Whisper and the rest get installed as it goes. Posting also needs a Buffer account and a Google developer key for YouTube; Claude walks you through both when you get to posting. Old phone video helps but is not required: a voice memo and a new clip are enough to start. You do not need to run anything in this repo yourself: the prompt tells your Claude to read it.

```text
I want to make a short vertical video most days, from clips on my phone and voice memos, with you as my editor. Set this up in this folder in stages, and ask me before each stage rather than building everything at once. This covers four things: knowing what footage I have, the edit, the check before posting, and the post.

HOW WE WORK
- I talk first. Most days I will record a voice memo, like I am explaining it to one person. Transcribe it and cut footage I already have to fit the words.
- Show me the cheapest cut first, within twenty minutes of my putting the memo or the clip in the inbox folder: the order, the cuts, the captions. In that rough cut, no cards, music, blur or logos. I get a second version only if I ask for one.
- Keep a rules file. Every note I give goes into it with the date. When a note is about a mistake, add a check that catches it, in the same edit. Read the file before you start each video.
- Give me a recommendation, not a menu. Use plain language.

THE FOOTAGE
- Before the first video, go through the video I already have (ask me where it is). For each clip write down what is in it, who is in it, where and when, from its frames and not its file name. For clips with talking, transcribe them and mark the moments worth using, with what was said and the times. Keep this as one index you can search.
- Never move, rename or delete my originals.
- When I shoot something new, add it to the index and tell me which video it could go in.

THE CUT
- Transcribe locally with Whisper, with word times, then force-align the words to the audio.
- Whisper leaves out ums. Transcribe a second time with a prompt that tells it to write the fillers down, and find where each um starts and stops from the audio. When it is only me talking, take um and uh out by default. When an um cannot come out without touching the word next to it, the word wins and the um stays. Tell me which ones stayed.
- Never place a cut from a word time alone. Measure the audio. A cut may land only in a real gap: about 150 ms of quiet, counting the air before the cut and the clear stretch after it. The short stop inside a last consonant (before the "ge" in "range", the "x" in "inbox") is not a gap, so listen after the cut as well, and listen for the hiss of the consonant finishing. Leave about a tenth of a second of air after my last word.
- After every render, measure every cut edge again and fail the render if one is inside a word. If I want a cut that lands mid-word on purpose, I will say so, and you mark that one as an exception.
- Transcribe the finished file again and compare it with the captions. No missing line, no words played twice at a join, no caption I did not say.
- One loudness for every video: -16 LUFS unless I pick another.

THE END
- Every finished video closes on the same short bumper, about three and a half seconds. Ask me what it shows. Build it once as an HTML animation rendered to frames, with the web address as a setting, and ask me which address before each video, with a suggested pick.

BEFORE ANYTHING POSTS
- When I say the cut is good, propose three titles, the caption or description for each platform I post to, and three frames for the cover with your pick. Build the cover: the picked frame with one short line of text on it. Use words I say in the video where you can. No marketing language where a plain fact would do.
- Then start a fresh agent for each platform, with the same written brief every day. Give it the video, the exact text that platform will show, the cover, and where to check each fact in the title and caption. Do not tell it why you made your choices. It answers SHIP or DO NOT SHIP, with what is wrong and the fix written out. Fix every blocker and have a fresh agent read it again.
- Show me the titles, the text, the cover, each verdict and what changed. Only then ask me about posting.
- Write a gate script that measures the exact file (size, length, loudness, audio and picture in sync, every cut edge, the captions against the audio, the title, the cover) and records the file's sha256. Record my yes against that hash.

POSTING
- Ask me which platforms. Use the platform's own API where it has one and a scheduling service where it does not. Keys stay in a file outside this folder, never in chat.
- The posting script refuses a file that was never measured, failed a check, was not approved, or changed by one byte or one word after my yes.
- Keep a ledger: every finished video, where it went and the link, written the same turn it posts.

A working version of most of this (everything but the footage index and the ledger), built for someone else's folders, is at https://github.com/iamJCbutyoucancallmeJC/video-skills. Read it for how each step was solved, then build mine for my folders. Do not copy its paths or its settings.

Before you build anything, ask me what you need to know.
```

This is the same prompt as on [How I made a video a day with Claude](https://jccangilla.com/writing/video-a-day.html), with the line about this repo added.
