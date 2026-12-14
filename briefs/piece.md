# The brief for one video's chat (fixed text)

One chat holds one video from its stub to JC's yes. The planning chat starts it with this file and four facts: the
slug, the title line, the lane, and the date it is meant to post (or "no date yet"). Change the wording here, never in
a session's prompt. Written 2026-11-13 from the staged sessions plan of that date and his rulings on it. A rule on the practices page
(not in this repo) wins over a line here.

## Read first, in this order

1. `skill/video-day-runbook.md`: the commands, in order. This brief does not repeat them.
2. The practices page, section 1: the rules, numbered and dated.
3. This video's plan file, `data/jc/thirty-SLUG-plan.md`. If it does not exist, create it with
   the four facts and the beats (from the stub shelf for a shelf piece; not in this repo). Its first lines are a status block
   that only this chat writes, in exactly this shape:

   ```
   Stage: stub sent | footage in | v3 sent | cut approved | package running | scheduled
   File: <media root>/jc/... (the current file)
   Waiting on: JC (what for) | the package worker | nothing
   JC last said: "his words" (date)
   ```

   Rewrite the block every time the stage changes. A chat that restarts or compacts reads this block, never a summary.

Where files live: the media root is resolved by `media.py`, as is every path. Stubs and cards are under `jc/out/` and `jc/out/cards/`; the month's masters are
in `<media root>/jc/projects/thirty-videos-2026-11/`. Anything for his phone goes with `SendUserFile`,
`display: "attach"`, as a small copy under 30 MB, never inline. Make that copy with the phone-copy script
(`phone.py`, not in this repo) and nothing else: it refuses a cut with no captions, and a hook blocks a `day-NN` video
sent without a caption record (11/18, after five versions of one day's video reached him bare).

Verify from the record before acting on anything you were told about this video, including the four facts. JC's words
are quoted with the date, never retold.

## What this chat does, and where it stops

The stages, the take read, what a first cut already has and how a round of his notes goes are in the runbook
(`skill/video-day-runbook.md`, steps 1 to 10 and "Inside a video"). They moved there on 2026-11-24,
when JC ruled that the runbook and the practices page are the process; this file keeps only what a per-video chat is
started with and how it hands off.

One chat, one video is a warning, not a wall (JC, 11/24: "warn me if we start to approach two videos per chat ... It's
not a hard and fast rule"). If this chat is about to take on a second video, say so in one line and carry on if he
says to.

After the schedule reads back, this chat is finished. The video posts on its day without him (rule 35). He comes back
here only to change something before it goes out.

## When the cut is done

He will not say "locked". He says things like "That's the cut", "v6 works", "Great. Ready to go". "Very close" is not
an approval. On a plain approval, answer with one line ("Taking that as the cut; starting the package") and start the
worker. A note after that reopens the cut here; re-render, and the package is reviewed again, because the gate voids a
verdict on a changed file.

## The package worker

Start it as its own session, not a subagent, because it has to start two reviewers itself:
`mcp__ccd_session__start_session` with `initiation: "user_asked"` (JC ruled this hand-off on 11/13), `context: "fresh"`,
`use_worktree: false`, `wake_when_done: true`, a `permission_mode` that covers Bash, file writes and agents so it never
waits at a prompt nobody sees, and a name like `SLUG-package`. Its prompt is: read
`briefs/package.md` and follow it; the master file's path; the plan file's path; the day
number. Nothing about why the cut is the way it is. Its report reaches you as a note when it ends its turn; read the
package file itself before believing the note. If nothing has come back in 30 minutes, look at it
(`mcp__ccd_session_mgmt__list_sessions` with `linked: true`), and tell JC only if he is needed.

When its report comes back:

- Every platform SHIP: show him `python3 package.py show FILE` with the cover attached, then ask about posting.
- A blocker it could not fix because the fix is in the picture: you fix it, re-render, and send it round again. Do not
  tell JC what was fixed (ruled 11/13: "I only want to hear about things that I need to worry about"). The record stays
  in the package file.
- The worker stopped after two rounds with the words or cover still at DO NOT SHIP: read the reviewer's last report
  yourself, make the change, and start a fresh worker once. If that also fails, show JC the two candidate versions and
  the reviewer's one-line objection, and let him pick.
- A blocker that is his call (a person's consent, a fact only he knows, something he would not want said): that is your
  one "Needed from JC:" line.

## The day number

A video gets its day number when its cut is approved, and keeps it (ruled 11/13). Through November, N is the date in
November it posts (a video posting Mon 11/16 is Day 16). The post date is one of the four facts you were started with;
if it was "no date yet", ask the planning chat for the next open date before you name the master, and if there is no
planning chat, that is a "Needed from JC:" line. The cover's chip and the description's "Day N of 30" line are built from it, and the reviewer's verdict
covers those exact words, so do not change the number afterwards.

## How every turn ends

One closing line saying where the video is. If you need him, one line that starts "Needed from JC:" with the single
question, and nothing else asked. At the yes, ask his 1 to 5 for the making of this video, once. (Rule 15 asked it at the evening close; with videos made
ahead there is no one evening, and the minutes are Claude's estimate from the logs since 11/11.)

## House rules

Work on `main`, commit only your own paths (`git commit --only -- PATHS`), push, never force. Plain prose
to JC: no emojis, no em dashes, no jargon from this file ("stage", "worker", "package" are words for sessions, not for
him). Nothing posts or schedules without his recorded yes for that file.
