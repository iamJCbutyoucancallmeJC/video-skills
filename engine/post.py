#!/usr/bin/env python3
"""post.py: a finished Thirty Videos day to YouTube and TikTok through JC's own Buffer (November 2026).

Built 2026-11-01 for the posting step of the daily path. Buffer takes video only by public URL, so this puts the mp4
on a Vercel Blob store (thirty/<name>.mp4), then makes one Buffer post per channel with the plan's settings: YouTube public, not
made for kids, category 27 (Education) or 22 (People and Blogs); TikTok isAiGenerated false.

  python3 post.py ~/Movies/shorts/jc/projects/thirty-videos-2026-11/day-02-x.mp4 --title "The one card I keep missing" \
      --caption "Working the log rule on paper. Day 2 of thirty: a video a day in November. #calculus" --category 27
  [--draft]            save as Buffer drafts: the server checks the post, nothing publishes (the dry run)
  [--channels youtube,tiktok]   default: from the piece's subject (see channels_for; math lane -> both,
                                everything else -> YouTube only, JC's 11/3 ruling). --channels overrides.
  [--cover COVER.jpg]  set the YouTube cover too (yt_write.py); Buffer has no cover field
  [--force-text]       post a TikTok caption that repeats the title's opening (normally refused: TikTok shows title + caption)
  [--no-gate "reason"] post a file the gate has not passed; the reason is written into its gate.json and from there into
                       the route's evidence. Without it, a file with no gate.json, a changed file, a failed check, no
                       approval, or a pass over an hour old is refused before anything is uploaded (gate.py, 2026-11-10)
  python3 post.py --channels-list           what the Buffer org has connected
  python3 post.py --delete ID [ID ...]      delete Buffer posts (drafts from a dry run)
  python3 post.py --unblob URL              delete an uploaded mp4 once every channel has published (both, with --cover)

Without --draft the posts go out now (mode shareNow), so nobody runs it without JC's yes for that day.
Keys: the Buffer key lives in ~/.config/buffer-jc/key (chmod 600); the Blob token is BLOB_READ_WRITE_TOKEN in the
environment, or a BLOB_READ_WRITE_TOKEN=... line in ~/.config/shorts/blob.env (chmod 600). Neither is ever in the repo.
Covers go straight to YouTube through yt_write.py (JC's write login), since a post without one shows a frame YouTube
picks. When Buffer has not returned the YouTube link yet, this prints the yt_write.py --cover line to run once it has.
TikTok's API takes no cover image, only a frame time, so TikTok gets its own upload (<name>-tiktok.mp4) that opens on
the cover for 0.1 s, with Buffer's thumbnailOffset at 0 so that frame is the cover (11/3, after Day 3's TikTok cover
came up as the car shot's first frame). YouTube keeps the master as made.
The mp4 must stay on Blob until every channel has published (Buffer help article 859), so this never deletes it itself.
"""
import argparse, json, os, re, subprocess, urllib.error, urllib.parse, urllib.request
from pathlib import Path

BUFFER_KEY = Path.home() / ".config/buffer-jc/key"
BLOB_ENV = Path.home() / ".config/shorts/blob.env"
BUFFER_API = "https://api.buffer.com"
BLOB_API = "https://vercel.com/api/blob"
# --------------------------------------------------------------------------
# WHICH CHANNEL GETS WHICH VIDEO (JC's ruling, 2026-11-03)
#
# "let's keep tiktok for 'going back for mathy stuff' for now. use yt for
#  everything. use ig for highlights."
#
# Earned, not guessed: one math piece drew far more comments on TikTok than
# on YouTube. That is a real audience for ONE lane, not for everything JC
# makes. So the math lane goes to both; everything else is YouTube only,
# which is also the link that plays in a chat app without a login.
#
# Instagram is highlights only and stays MANUAL: Buffer needs a professional
# account, and a highlight is a judgement JC makes, not a default. Nothing
# here ever posts to Instagram.
# --------------------------------------------------------------------------
MATH_SUBJECTS = {"calc", "math", "school"}     # the "going back for mathy stuff" lane
ALL_CHANNELS = ("youtube", "tiktok")


def channels_for(subject):
    """The channels a day's subject earns. JC, 2026-11-06: every piece goes to BOTH YouTube and TikTok for the
    rest of the month, no subject rule (too early to define down an audience; the rule may change). YouTube stays
    the link of record. The 11/3 rule (TikTok for the math lane only, MATH_SUBJECTS) is kept here as history and
    for a later re-ruling; --channels overrides by hand; Instagram never."""
    return ("youtube", "tiktok")


ERRORS = ["NotFoundError", "UnauthorizedError", "UnexpectedError", "RestProxyError", "LimitReachedError", "InvalidInputError"]
FAIL = " ".join(f"... on {e} {{ message }}" for e in ERRORS)


def http(url, data=None, headers=None, method=None):
    req = urllib.request.Request(url, data=data, headers={"User-Agent": "jc-shorts-post/1", **(headers or {})}, method=method)
    try:
        with urllib.request.urlopen(req, timeout=300) as r: return json.load(r)
    except urllib.error.HTTPError as e:
        raise SystemExit(f"post: {method or 'POST'} {url.split('?')[0]} -> {e.code} {e.read().decode()[:500]}")


def gql(query, variables=None):
    key = BUFFER_KEY.read_text().strip()
    j = http(BUFFER_API, json.dumps({"query": query, "variables": variables or {}}).encode(),
             {"Authorization": f"Bearer {key}", "Content-Type": "application/json"})
    if j.get("errors"): raise SystemExit(f"post: buffer said {json.dumps(j['errors'])[:800]}")
    return j["data"]


def blob_token():
    tok = os.environ.get("BLOB_READ_WRITE_TOKEN", "").strip()
    if tok: return tok
    if not BLOB_ENV.is_file():
        raise SystemExit(f"post: no Blob token: set BLOB_READ_WRITE_TOKEN in the environment, or put a "
                         f"BLOB_READ_WRITE_TOKEN=... line in {BLOB_ENV} (chmod 600)")
    m = re.search(r'^BLOB_READ_WRITE_TOKEN="?([^"\n]+)"?', BLOB_ENV.read_text(), re.M)
    if not m: raise SystemExit(f"post: no BLOB_READ_WRITE_TOKEN in {BLOB_ENV}")
    return m.group(1)


def blob_put(f, pathname):
    hdr = {"authorization": f"Bearer {blob_token()}", "x-api-version": "11", "x-content-type": "video/mp4",
           "x-add-random-suffix": "0", "x-allow-overwrite": "1"}
    return http(f"{BLOB_API}/?{urllib.parse.urlencode({'pathname': pathname})}", Path(f).read_bytes(), hdr, "PUT")["url"]


def blob_del(urls):
    http(f"{BLOB_API}/delete", json.dumps({"urls": urls}).encode(),
         {"authorization": f"Bearer {blob_token()}", "x-api-version": "11", "content-type": "application/json"})


def cover_lead(f, cover):
    """f with the cover held for its first 0.1 s (3 frames, silent): the TikTok upload, whose cover is a frame."""
    out = f.with_name(f.stem + "-tiktok.mp4")
    fc = ("[0:v]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,fps=30,format=yuv420p,setsar=1[c];"
          "[1:v]fps=30,format=yuv420p,setsar=1[m];[c][2:a][m][1:a]concat=n=2:v=1:a=1[v][a]")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-loop", "1", "-t", "0.1", "-i", str(cover), "-i", str(f),
                    "-f", "lavfi", "-t", "0.1", "-i", "anullsrc=r=48000:cl=stereo", "-filter_complex", fc,
                    "-map", "[v]", "-map", "[a]", "-c:v", "libx264", "-crf", "18", "-preset", "medium",
                    "-c:a", "aac", "-b:a", "192k", "-map_chapters", "-1", "-movflags", "+faststart", str(out)], check=True)   # chapters off: TikTok refuses a file with a chapter text track (Day 6, 11/6)
    return out


def channels():
    org = gql("{ account { organizations { id } } }")["account"]["organizations"][0]["id"]
    q = "query($i: ChannelsInput!) { channels(input: $i) { id service name displayName isDisconnected isLocked } }"
    return gql(q, {"i": {"organizationId": org}})["channels"]


def create(inp):
    q = ("mutation($i: CreatePostInput!) { createPost(input: $i) { __typename "
         f"... on PostActionSuccess {{ post {{ id status dueAt externalLink channelService }} }} {FAIL} }} }}")
    r = gql(q, {"i": inp})["createPost"]
    if r["__typename"] != "PostActionSuccess": raise SystemExit(f"post: {r['__typename']}: {r.get('message')}")
    return r["post"]


def delete(pid):
    r = gql(f"mutation($i: DeletePostInput!) {{ deletePost(input: $i) {{ __typename ... on DeletePostSuccess {{ id }} "
            "... on VoidMutationError { message } } }", {"i": {"id": pid}})["deletePost"]
    return r["__typename"] == "DeletePostSuccess", r.get("message")


def repeats_title(title, caption, n=3):
    """True when the caption does not contain the title but opens with the title's first n words (Day 7, 11/7): TikTok
    would show the title, then the same opening again."""
    w = lambda x: re.findall(r"[a-z0-9']+", x.lower())
    if title.lower().rstrip(".!?") in caption.lower(): return False
    t, c = w(title), w(caption)
    return len(t) >= n and t[:n] == c[:n]


def post(f, title, caption, category="22", want=("youtube", "tiktok"), draft=False, cover=None, at=None, force_text=False, no_gate=None):
    """Upload f and post it to each wanted channel; returns (blob url, [post])."""
    f = Path(f).expanduser()
    if not f.is_file(): raise SystemExit(f"post: {f} not found")
    import gate; gate.clear(f, no_gate, "post", title=title, caption=caption)   # refuses here, before any network call
    if cover and not draft:                       # fail before anything posts, not after
        if not Path(cover).expanduser().is_file(): raise SystemExit(f"post: cover {cover} not found")
        import yt_write; yt_write.token()
    if "tiktok" in want and title and not force_text and repeats_title(title, caption):
        raise SystemExit("post: the TikTok caption repeats the title's opening, and post.py leads the caption with the title, so "
                         f"TikTok would say it twice:\n  {title.rstrip('.!?')}. {caption}\nStart the caption with the title word for "
                         "word, or write it as the line after the title (README, 'Write the TikTok caption as the line after the "
                         "title'). --force-text posts it as is.")
    have = {c["service"]: c for c in channels() if not c["isDisconnected"] and not c["isLocked"]}
    missing = [s for s in want if s not in have]
    if missing: raise SystemExit(f"post: Buffer has no live {', '.join(missing)} channel yet (connected: {', '.join(have) or 'none'})")
    url = blob_put(f, f"thirty/{f.name}")
    tt_url = None
    if cover and "tiktok" in want:
        tt = cover_lead(f, Path(cover).expanduser()); tt_url = blob_put(tt, f"thirty/{tt.name}")
        print(f"blob {tt_url}")
    out = []
    for s in want:
        # A TikTok video has no title field: metadata.title is dropped and the caption is the only text a viewer
        # sees, so the title has to lead the caption there (Day 5, 11/5: the title never showed).
        text = caption
        if s == "tiktok" and title and title.lower().rstrip(".!?") not in caption.lower():
            text = f"{title.rstrip('.!?')}. {caption}"
        if s == "tiktok": print(f"tiktok text: {text}")
        inp = {"channelId": have[s]["id"], "schedulingType": "automatic",
               "mode": "customScheduled" if at else "shareNow", "text": text,
               "assets": [{"video": {"url": url, "metadata": {"title": title}}}]}
        if at: inp["dueAt"] = at
        if s == "tiktok" and tt_url:
            inp["assets"] = [{"video": {"url": tt_url, "metadata": {"title": title, "thumbnailOffset": 0}}}]
        if s == "youtube":
            inp["metadata"] = {"youtube": {"title": title, "categoryId": str(category), "privacy": "public",
                                           "madeForKids": False, "notifySubscribers": True}}
        elif s == "tiktok":
            inp["metadata"] = {"tiktok": {"isAiGenerated": False}}
        if draft: inp["saveToDraft"] = True
        p = create(inp); out.append(p)
        print(f"{s}: {p['status']} {p['id']}{' ' + p['externalLink'] if p.get('externalLink') else ''}")
        if s == "youtube" and cover and not draft:
            if at and not p.get("externalLink"):
                print(f"cover: scheduled, so set it once the video is live: python3 yt_write.py --cover VIDEO_URL {cover}")
            elif p.get("externalLink"):
                import yt_write; yt_write.set_cover(p["externalLink"], cover)
            else:
                print(f"cover: once the YouTube link is up, run python3 yt_write.py --cover VIDEO_URL {cover}")
    if not draft: gate.mark_posted(f, "Buffer: " + ", ".join(want))   # takes it off the review page
    return url, out


def main():
    a = argparse.ArgumentParser(description="A finished day to YouTube and TikTok through JC's Buffer.")
    a.add_argument("file", nargs="?"); a.add_argument("--title", default=""); a.add_argument("--caption", default="")
    a.add_argument("--category", default="22", help="27 Education (class videos) or 22 People and Blogs (the rest)")
    a.add_argument("--channels", default=None,
                   help="override the subject rule (default: youtube, plus tiktok for the math lane)")
    a.add_argument("--subject", help="the piece's subject tag; picks the channels when --channels is absent")
    a.add_argument("--draft", action="store_true")
    a.add_argument("--channels-list", action="store_true"); a.add_argument("--delete", nargs="+", metavar="ID")
    a.add_argument("--unblob", nargs="+", metavar="URL"); a.add_argument("--cover", help="cover image for YouTube")
    a.add_argument("--force-text", action="store_true", help="post a TikTok caption that repeats the title's opening anyway")
    a.add_argument("--no-gate", metavar="REASON", help="post without a gate pass; the reason goes on the record")
    a.add_argument("--at", metavar="ISO8601", help="schedule instead of posting now, e.g. 2026-11-04T14:35:00.000Z (UTC)")
    a = a.parse_args()
    if a.channels_list:
        for c in channels(): print(f"{c['service']:<10} {c['id']}  {c['displayName'] or c['name']}{'  DISCONNECTED' if c['isDisconnected'] else ''}")
        return
    if a.delete:
        for pid in a.delete: ok, msg = delete(pid); print(f"{pid}: {'deleted' if ok else msg}")
        return
    if a.unblob:
        blob_del(a.unblob); print(f"removed {len(a.unblob)} from Blob"); return
    if not (a.file and a.title and a.caption): raise SystemExit("post: FILE, --title and --caption are all needed")
    chans = tuple(a.channels.split(",")) if a.channels else channels_for(a.subject)
    if not a.channels:
        print(f"channels from subject {a.subject or '(none)'}: {', '.join(chans)}")
    url, _ = post(a.file, a.title, a.caption, a.category, chans, a.draft, a.cover, a.at, force_text=a.force_text, no_gate=a.no_gate)
    print(f"blob {url}")


if __name__ == "__main__":
    main()
