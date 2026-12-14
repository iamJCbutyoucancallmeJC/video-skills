---
title: "A video, one page: from 'what video should I make' to scheduled on his word"
description: "THE page for the order of work on any video of JC's (the thirty, a piece for his practice, a recording he owes), read at the start of any video session. Step 0 is the answer to 'what video should I make': the recordings he already owes, then the menu, each with the 'you record' line (what he records, what he looks at, what exists, what Claude does, when it posts). Then eleven steps in order with their commands, how a round of his notes goes, and the post package before any question about posting. Rules live on the practices page. Status: LIVE. DECEMBER RULINGS folded 2026-12-01 (he starts it; one round of asks at the end; three lanes; 31 in 31; the review page opens on where to start). Written 2026-11-11; FOLDED 2026-11-24 on JC's ruling: this page and the practices page are the process, everything else is detail behind a step or history."
---

# A video, one page

Read this at the start of any session that makes a video for JC, whether it is one of the thirty, a piece for his
practice or a recording sitting on his task list. It is the order of work, what he is told, and where each step's
detail lives. The rules are on the practices page (numbered, dated; not in this repo, cited here as "practices rule
N"), and a rule there wins over a line here.

**Two pages are the process (JC ruled 11/24: "1, 2, 5, and 6, yes").** This one and the practices page. If a step is
not on this page, it is not a step: add it here, in place, with the date. Do not write a new process doc, and do not
make up a step in the session. He has said the process felt made up four times (11/11, 11/13, 11/18, 11/24); each of
the first three was answered with a new layer and none was retired. An audit on 11/24 folded them into this page.

**One page added on his word, 11/26:** the story runbook (not in this repo), the story of a piece settled before the
cut ("Write a new run book around what we're finding from a bottoms-up perspective on this story stuff"). Step 1
points to it since 11/27, on his word.

**December, ruled 11/30 and 12/1 (practices rules 43 to 47).** Subtractions, in place:

- **He starts it.** When he shows up with an idea or footage, the first answer is two things: what already exists on it (files and places in them) and what he records. The menu (step 0) is for when he asks what to make.
- **One round of asks, at the end.** Claude picks the title, the cover and the bumper, and step 8 shows him the package once with the picks made, for one yes. The bumper ask is retired for his own videos.
- **Not asked any more:** his 1 to 5, a day number before he says post it, and use, bank or drop on phone clips.
- **Three lanes on the feeds:** three subjects of his own. A build or tools piece is not made for YouTube or TikTok.
- **The goal is 31 videos in 31 days,** kept as a count on the review page, never as a slate of dated pieces.
- **A recording he makes is found, never waited for (12/1).** JC recorded a new opening one morning; it sat in Downloads for four hours while the page kept asking him to record it. His words: "It's in my downloads folder on this machine, and it's not incorporated into the cut". So every video session opens with two reads before anything else: what he sent on the review page (`review.py pull`, not in this repo) and a look for new takes since the last cut (`ls -t ~/Downloads | head`, the phone clip scan and the voice memo list; `clips.py` and the voice memo fetcher are not in this repo). A new take that matches a row asking for a recording is cut in the same session and the row's `recordedAt` is set, whether or not he tapped "I recorded it". The tap is a courtesy, not the trigger.
- **Where to start is the review page's first screen** (`review.py priorities`, not in this repo, prints the same thing): one thing, then the pieces in progress with what each still needs.

All commands run from `engine/`. `P` is the month's project folder under the media root,
`<media root>/jc/projects/thirty-videos-2026-11` (`media.py` resolves the media root); `FILE` is the master,
`$P/day-NN-slug.mp4`.

## The day, in order

| # | Step | Command | Detail lives in |
|---|---|---|---|
| 0 | **The answer, whenever he asks what video to make.** First the recordings he already owes, then the menu: eight choices across the lanes. Every entry carries the "you record" line, so he never has to ask what he records, for how long, or what to look at. Paste it as text. Section "Step 0" below. | The menu: `ideas.py menu` (not in this repo), with a filter for what can be cut from footage on hand, a filter for more of one lane, and a way to look without rotating | below |
| 1 | **The brief (changed 2026-11-27 on his word: "ok to move to this new step1").** Read the pick's plan file. Before any stub or cut, name the kind of story, fill that kind's template from the tape (the story runbook's templates), and wait for his word. Every slot is his own line quoted with file and time, or "not on tape, he records it". Where the footage holds two stories, one line each and he picks. Name the register. His answer goes on the plan file in his words. A stub is the real picture in order with open stretches for his voice (practices rule 34), from the bank; a piece with no footage yet gets a beat card and the session says so. The card is a landing and a menu of beats, not a script. He records the day before it posts. | List the bank of stubs and print the beat card for the pick (`bank_stub.py`, `stub-shelf.py`; not in this repo); the plan file is one markdown file per piece | practices rules 18, 25, 28, 34 |
| 2 | **Footage in.** Search what already exists before opening new footage, then ingest. Footage on Drive comes down for the render and goes back. | Search the moments index by words (`moments.py query`, not in this repo); `python3 shorts.py ingest FILE --property jc --id ID --title "..."`; the phone clip reader (`clips.py`, not in this repo) | the `shorts.py` docstring (ingest, align) |
| 3 | **The least-lift cut first, within 20 minutes.** Order, cuts, captions. No cards, blur, beds or logos. Send the phone copy as an attachment, under 30 MB. A second version needs him to say "go further". | `python3 shorts.py propose`, `render`; or `python3 day.py N CLIP[:A-B] ... --bumper V --slug S --sheet` for a clip that is already the video or a day joined from several takes. `day.py` burns captions by default since 11/18 (`python3 caption.py FILE --text` to read them against the audio, `--fix "heard=Shown"` for a misheard word). The phone copy is made by one script (`phone.py`, not in this repo); it refuses a file with no captions, and a hook blocks the send. **A piece made of several clips** (a memo over picture, a move over a page, a card) is a cut file and one command, never hand-written ffmpeg: `python3 piece.py CUT.json --phone` (`--example` to start one, `--plan` to read it); each round of his notes is an edit to the cut file | practices rules 1, 2; the bumper is `bumper/README.md` |
| 4 | **Ends and ums, before he sees it.** His ums and long pauses out, every last word whole; the word wins over the um. Since 11/13 the engine does both by default on his takes (edge rule v2, fillers and "like" out; `SHORTS_EDGE=v1` is the way back). Still run the check and treat `runon` as a cut-off word. | `python3 shorts.py cutcheck ID --property jc` | practices rule 32; `cutedge.py` |
| 5 | **His notes, then the final file.** Every note he gives, in chat or on the page, goes on the file's record in his words, with the second it is about when he names one: `python3 gate.py note FILE "his words" --at SECONDS` (the review page does this itself). Blur last and least. Captions checked against the audio. Consent for any other voice or face goes on the ledger row now. Tag the row. | `python3 shorts.py qc`; tag the ledger row with subject, day and consent ("who, when") (`video-ledger.py tag`, not in this repo) | practices rules 8, 9; the chart of the kinds of shot allowed (`shotchart.py`, not in this repo) |
| 6 | **The post package.** Do this without being asked, as soon as he says the cut is good. Steps 6a to 6e below. | `python3 package.py start \| brief \| verdict \| revise \| show` | below; `briefs/adversary-brief.md`; the thumbnail practice doc (not in this repo) |
| 7 | **The gate.** Twelve checks on the exact file. Check 9 wants the title, the caption, a "Day N of 30" line and a site address; check 12 wants the package and a SHIP per platform. Fix and re-measure until it reads "measured, not approved". | `python3 gate.py FILE --day N [--others]` | `gate.py` docstring |
| 8 | **Show him once, with the picks made (12/1, practices rule 44).** Paste `package.py show`: the title picked (the other two under it), each platform's text, the cover, the bumper used, each verdict and what changed on it. One question: schedule it, or what to change. His yes is recorded against the file; it lasts an hour. | `python3 package.py show FILE`; `python3 gate.py approve FILE --via "his words, where, when"` or `gate.py serve` | practices rule 3 |
| 9 | **Schedule for 6:30 am.** A piece he approved posts without him (rule 35). Both channels, YouTube the link of record. Upload private with the cover, read it back, then schedule. | `python3 yt_write.py --upload FILE --title "$(cat $P/day-NN-title.txt)" --description "$(cat $P/day-NN-description.txt)" --category 22 --thumb COVER --publish-at ISO`; `python3 post.py FILE --channels tiktok --title ... --caption "$(cat $P/day-NN-tiktok-caption.txt)" --cover COVER --at ISO` | practices rules 12, 25, 29; `post.py channels_for` is the channel rule, never a line in a doc |
| 10 | **Route and tag, the same turn.** The gate's line, with the adversary's verdict in it, becomes the route's evidence. Then the day's handoff line. Then close the notes: `python3 gate.py notes --open` must come back empty, so each note he gave gets `python3 gate.py became FILE N "..."` naming the practices rule, the check, the `shots.json` edit, or "one-off, no rule", and the rule or check itself changes in the same commit (practices rule 36). **And the "Pick up here" block (12/1):** every cutting session, each time a cut goes onto the review page and not only at posting, writes the block for that version at the end of the piece's plan file, in place, dated: Row (slug, version, master, phone copy), Build (the exact commands in order, and whether they were run or only read), Cut list, Sources, Captions (the `--until` and `--fix` values), Who is in it, Credits (and whether a rebuild calls an outside tool), Open with him, and a last line `Unattended:` that is `not yet: ...` or `no: reason`. The unattended recut job reads the last block that names the row; a row whose block is missing or names an older version gets a plain no to every small note. The recut job can list which rows qualify, and can prove a row by rebuilding its cut unchanged, which sets the line to yes (`review-autostart.py`, not in this repo). | Record the route on the ledger with where it went and the URL (`video-ledger.py route`, not in this repo); write the day's handoff line | practices rules 5, 10, 11, 15 |
| 11 | **The next-morning read.** Both posts landed (YouTube public, Buffer `sent`), the TikTok address added to the route, the Blob copy removed, the first views. Comments are their own loop. | Read the view snapshot and add the TikTok URL to the route (`video_snapshot.py`, `video-ledger.py`; not in this repo); `python3 post.py --unblob URL` | `post.py` docstring |

## Step 0, what he is told when he asks

JC, 11/24: "I want us to move to a place where I can just say, what video should I make? And you say exactly what
you need." That day he opened a queued recording task and got three answers in five minutes: a teleprompter app he
does not have, then "this is an audio recording", then "video is better".

**The answer always holds seven things**, and the menu prints them:

1. The piece, in one line of his words.
2. Why this one: it is owed (a task with a date), or it is a choice from the bank.
3. **You record:** video or audio or nothing; the device; to camera or voiceover; about how long; where.
4. **Look at:** what is in front of him while he records. A file that opens, or a card already on his phone.
5. **Exists:** what is on disk for it, as files and places in them. A `lookup:` is searched before the menu prints.
6. **Then:** what Claude does without him once the take lands.
7. **Posts:** when, and what has to be true first (a consent, a yes).

**Owed comes first.** The menu opens with every open task that is his to record (a title that starts Record, Shoot
or Film, or a context that carries a "You record:" line). A recording task cannot be filed without the line, in this
shape: `format=video; how=to camera; length=about 15 minutes; where=...; look=...; exists=...; then=...; posts=...; clips=yes`.
A task already filed gets the line appended to its context ("You record: ... Look at: ... Exists: ... Then: ... Posts: ...").
If the menu prints "NO You record LINE" under a task, write the line before he opens it, from the record, and ask
him only for what the record cannot say. (The task store and its scripts are not in this repo.)

**When a recording will be cut into clips, the ask is video on the phone** (JC ruled 11/24, practices rule 39).
The task filer refuses `clips=yes` with any other format.

**The teleprompter is an outside tool, choice pending** (JC, 11/24: "I think we just need a external solution").
Until he picks one, "Look at" is a page open on the Mac or a card on his phone, never an app he has to set up.
**On trial from 11/24 (JC: "Yes, try it"): Open Prompter,** a free iPhone app that reads `.md` files straight from an iCloud Drive folder. Claude writes the beats as headings and bullets to `~/Library/Mobile Documents/com~apple~CloudDocs/Prompter/SLUG.md`. Untested until the first take: stepping beat by beat, voice tracking on unscripted talk, front camera only, any watermark. Fallback if it fails: Teleprompter for Video (free to 750 characters, manual import). The page on the Mac stays the "Look at" of record until the trial passes.

**One chat, one video, as a warning and not a wall** (JC, 11/24: "warn me if we start to approach two videos per
chat ... It's not a hard and fast rule"). When a chat is about to take on a second video, say so in one line and
carry on if he says to.

JC, 11/18: "I show up and be like, okay, what's today's video? And it's like one of two choices, and I don't like
either of those choices." And: "I'm also always saying, oh, don't we have a video about this? And then the agent or
the session finds that video miraculously, but it doesn't feel like it's starting from a place where it knows that
there's some amount of video out there to tell the story." The 11/18 audit of every session since 11/2: he asked
what the video was 16 times and got one topic 12 times; in all six cases where footage was wanted, the session
searched only after he asked.

So, the rules of the bank.

1. **The menu rotates.** An idea shown and not picked drops behind the ones he has not seen. If he wants more of a
   kind, filter by lane; if he has no time to shoot, filter to what is ready. The original dated slate ended at
   Day 25; there is no plan's pick to name after it.
2. **Footage first, unasked.** Every idea carries the clips it was read from (`photos:<uuid8>` is a Photos clip, read
   at `<media root>/jc/photos-read/`; `moments:<source>/<mNN>` is a span in the moments index; `calls:<name>` with a
   minute and second is JC's own track of a recorded call, file `jc/src/<name>.mp4`). The menu prints them as paths.
   He is never the one to say "don't we have video of this".
3. **The bank has a floor.** The menu names any lane under three live ideas. A thin lane is refilled the same day,
   without asking: a reader goes back to the footage digests for that lane and the result is imported into the idea
   pool. His own ideas come in directly and through the inbox, and outrank a reader's.
4. **Ten picture stubs stand ready** (JC, 11/18: "a bank of 10 that could go up if I don't have a daily video").
   Files `jc/out/bank/bank-<id>-<slug>-stub.mp4`. When he records against one, his voice replaces the strips and it
   goes through steps 3 to 11. Under ten, cut more from the ready ideas. The twenty title-card stub videos of 11/11
   are struck (11/24); their beat cards stay.
5. **An idea from a reader is a proposal.** Nothing is queued, shot or cut on it until his word
   (yes, today, no or later, recorded on the idea). A `no` leaves the menu for good.

## Inside a video: the take, the first cut, a round of notes

Moved here 11/24 from `briefs/piece.md`, which now holds only what a per-video chat is started with.

- **Footage.** Find the takes yourself: Downloads, AirDrop, Voice Memos, the Photos read
  (`ls -t ~/Downloads | head`, then the phone clip scan and the voice memo list).
  Name what you found. Do not ask him where it is unless you looked and found nothing.
- **The take read.** Three lines before any cut: which take, which beats landed and what is missing, whether the
  sound will hold. If a beat or the sound needs another take, ask now, and start the cut without waiting.
- **The first cut** has, before he sees it: ums and filler out, every last word whole, captions on and read against
  the audio with proper names capitalized, levels matched between takes. No cards, blur, beds or logos yet.
- **With each version:** the file as an attachment under 30 MB (never inline), the running length against the
  target, and a short numbered timeline so he can say "0:14" or "line 6".
- **His notes** come as one dictated message of four to eight, mixed. Answer his questions first. Then one new file
  and a receipt, one line per note: done and where, or not done and why.
- **Never a second version he did not ask for.** If a note reads two ways, take the likelier, say which, keep going.
- **Add nothing he did not ask for:** no new kind of shot outside the shot chart, no restructure. From round two,
  real logos as cards and on-screen type in the design system go in unasked (he has asked on five days).
- **The cut is done** when he says so in his own words ("That's the cut", "v6 works", "Great. Ready to go"). "Very
  close" is not an approval. Answer with one line and start the post package.
- **A side job** he starts mid-cut (a brand, an engine fix) is not this video's work. Say so in one line.

## Step 6, the post package

JC, 11/11: "every day the session cuts until done and then asks is it okay to post or schedule a post? But my process
always is, okay, propose a caption, a screen grab, and a description, and then run as adversarial agent against what
you propose, and then see what the feedback is and make changes based upon the feedback. We do that every time now.
And so why isn't that part of your process? ... it should be built in for how we do this going forward."

So a session never arrives at "is it okay to post" with the words missing. It arrives with a reviewed package.

**6a. Propose.** Write beside the master:

- `day-NN-titles.txt`: three title candidates, one per line. Two short sentences at most, the second a turn, from words
  he says in the piece where they exist. `day-NN-title.txt` holds the pick.
- `day-NN-description.txt` (YouTube): the claim in the first 100 characters; the day line, one site address and two
  hashtags last. `day-NN-tiktok-caption.txt` (TikTok): written as the line after the title, never the title again,
  because `post.py` puts the title first. A closing question only if a stranger could answer it from their own life.
- Three cover frames and a pick: look at the sheet, choose three moments (eyes open, to the lens, mid-expression), then
  `python3 package.py start FILE --frames T1 T2 T3 --pick N`. Build the cover from the pick by the house pattern
  (the day chip top left, a three-line hook under his chin, his face clear) and look at it 200 px wide beside the last
  two days before anyone else does.

The register, in his words (11/11): "don't write marketing language if material information is better to convey the
intended thing. don't be gimmicky." That is what "Claude writes no hooks" means in the idea pool; it is not a ban on
proposing.

These are proposals in his voice for him to accept, change or throw out. They are not placeholders, and he is not asked
to write them first.

**6b. An adversary per platform, the same brief every day.** `python3 package.py brief FILE --platform youtube` and
again with `tiktok`. Each prints a complete prompt: the fixed text in `briefs/adversary-brief.md` plus
this file's paths, the exact text that platform will show, the other candidates, the ledger row and the fact sources
(add the day's with `start --facts PATH`). Hand each to a fresh agent whole and unchanged, with nothing about why the
choices were made. The two can run at once. Save each report to a file.

**6c. Record the verdict.** `python3 package.py verdict FILE --platform P --report REPORT.txt`. It is kept against the
file, the words and the cover as they were read.

**6d. Revise.**

- DO NOT SHIP: fix every blocker, then a fresh reviewer again (a new `brief`, a new `verdict`). Nothing revises a
  DO NOT SHIP away.
- SHIP with recommendations: take the ones that are right, change the files, then
  `python3 package.py revise FILE --platform P --note "took: ...; declined: ... because ..."`. Declining is allowed when
  the recommendation runs against one of his own rules or a fact of record; the reason goes in the note.
- A re-render after the verdict changes the file, so the verdict no longer covers it: review again.

**6e. Show him.** `python3 package.py show FILE`, pasted as text with the cover attached: the three titles and the
pick, each platform's text, the frames, each verdict by pass, and what changed. Then, and not before, the question
about scheduling (step 8).

Gate check 12 fails a file with no package, fewer than three titles or frames, no built cover, a platform with no
SHIP, or words, cover or file that changed after the verdict. It is enforced from Day 13, and from 11/12 on a file
with no day number; before that it warns. A YouTube-only piece (a Short cut from a day) says so:
`package.py start FILE --platforms youtube --title F --description F --titles F`.

## How he ran it by hand (the record behind step 6)

From the session transcripts and the day plans. He asked in his own words each time, and the wording drifted toward a
fixed shape. The subjects of the videos are left out here; what each read was given and what it changed is the point.

| Day | His words | What the adversary was given | Verdict | What changed |
|---|---|---|---|---|
| 9 | "pls produce a very compelling screen grab, title and captions. run an adversial agent that confirms your choices are good. then post if they are verified good" | One agent, both platforms: the file, cover, title, description, TikTok caption, the facts of record, five numbered standards (captions match audio, no clipped word, the design system, his voice, the cover at 200 px) | Pass 1 DO NOT SHIP, three blockers. Pass 2 SHIP | Cover card moved out of the bottom 15% and the pill inside TikTok's grid crop; the TikTok caption no longer restated the title; a count in the description squared with the count on screen; caption punctuation; a pause closed. Three recommendations declined because they ran against his own rules |
| 10 | "Pls propose title captions and cover art. Run an adversial agent on your choices. Make edits accordingly. And then post" | One agent, YouTube: title, description, 16:9 thumbnail, 9:16 cover, caption text, frame sheet, the day plan, the fact file, the posting plan, the last three titles | Pass 1 DO NOT SHIP: the gate, and four facts in the description. Pass 2 SHIP | The title turned on the surprise (the draft repeated the thumbnail); four facts corrected; tighter thumbnail crop; the eyes-open photo; a stray caption found and re-rendered. Two recommendations declined with reasons |
| 10, TikTok | "prepare the TikTok as if you're going to post it, run an adversarial agent, make sure that the caption and descriptions work for that audience", then "if review is addressed, then post" | A second agent for TikTok alone: the exact joined text, the opening frame, the audience notes, past captions | SHIP, no blockers | Its replacement caption taken whole. He had to ask why it was not on TikTok: the session had read an old channel rule from a doc |
| 10, the Short | "Yes, review and post" | A third agent: title, description, cover, end card, the cut | DO NOT SHIP, two blockers | A title that claimed an outcome the video does not show; "linked below" that was not true until he set the Related video in Studio, so it stayed private until he did |
| 11 | "build out the proposed titles, captions for both yt and titkok. run an adversial session to make that the choices work. take the adversary's suggestions. once final, set up for posting tmrw AM" | One agent, both platforms: the words, the cover, the transcript, the project's README and live page, the gate's rules for check 9 | SHIP, no blockers | Every copy recommendation taken (a vague phrase in the title tied to the subject; the cover carries the payoff, not the title; a misquote fixed; missing dates added). Declined: blurring a small object on a moving phone |

Where the days differed, and what the built step settles: one reviewer for both platforms (Days 9, 11) or one each
(Day 10); the step uses one each, because the Day 10 TikTok read found what the YouTube read had no reason to look for.
Each brief was written fresh, so the standards moved with the session; the brief is now one file. Three title
candidates and three frames were never produced on those days (he was shown one of each). Three is the planning
session's number, not his: his word is "propose". It is kept because a reviewer can only say "the other one is better"
if there is another one, and it is his to strike. The order held
every time: propose, adversary, revise, then post or schedule on his word. On two of the three days the first verdict
was DO NOT SHIP, which is the argument for the step.

## What this page does not cover

A client's video (in the client's voice, on the client's yes; it has its own intake runbook, not in this repo).
Instagram, which is by hand. The comment loop. The Sunday tables. A trial of an outside tool runs its real days by
this page.

## Rulings folded in

- **11/24, JC, on the audit's six calls:** "1, 2, 5, and 6, yes. On 3, warn me if we start to approach two videos
  per chat, but don't. It's not a hard and fast rule. On 4, I think we just need a external solution. So can you
  evaluate those?" Folded: two pages are the process; the dead rules struck on the practices page; video on the
  phone when clips will be cut; the "you record" line and the owed list built into the menu and the task filer;
  the chat warning; the teleprompter as an outside tool, choice pending.
