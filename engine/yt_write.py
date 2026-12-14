#!/usr/bin/env python3
"""yt_write.py: write access to JC's YouTube channel through the Desktop OAuth client (November 2026).

Built 2026-11-03 after Day 3 went live with a frame YouTube picked itself: Buffer posts the video but has no cover
field, and the only YouTube credential was read-only (comment-read.py). This holds the write login every shorts script
shares: scope youtube (manage videos, titles, descriptions, covers) plus youtube.upload.

  python3 yt_write.py --auth                     consent once in the browser (JC picks the account that owns the channel)
  [--no-browser]       print the URL instead; open it in a private window signed in to that one account (a browser
                       signed in to several Google accounts hit a 400 on the channel picker, 11/3)
  python3 yt_write.py --whoami                   which channel the token writes to
  python3 yt_write.py --cover VIDEO FILE.jpg     set a video's cover (VIDEO is an id or any YouTube URL); post.py calls this
  python3 yt_write.py --upload FILE --title T --description D [--thumb COVER.jpg] [--category 22]
                       upload PRIVATE, wait for processing, set the cover. Nothing is public yet.
  python3 yt_write.py --publish VIDEO            flip it to public, once the cover is right
  python3 yt_write.py --set-meta VIDEO --description "..." [--title T] [--category 22]
                       change a live video's words without re-uploading it. videos.update REPLACES the snippet it is
                       given and requires title and categoryId, so the current snippet is read first and only the
                       named fields change. An omitted (or empty) --title / --description leaves that field alone.
                       Together these are the only way to publish with the right thumbnail: Buffer has no thumbnail
                       field, so a Buffer day goes public on a frame YouTube chose and is covered minutes later.
  python3 yt_write.py --comments VIDEO           every comment thread on a video, newest first (the daily queue's read)
  python3 yt_write.py --reply COMMENT_ID "text"  reply to a comment (JC's press only; comment-replies.py calls this)
  python3 yt_write.py --daily VIDEO [--start D --end D]   views / likes / comments per day (YouTube Analytics;
                       scope yt-analytics.readonly, added 2026-11-07 for posting-time reads)

Client secret: a Google OAuth Desktop client's JSON, at the path in YT_CLIENT_SECRET or else at
~/.config/shorts/google-oauth-client.json; only --auth reads it. Token on disk only at
~/.config/shorts/youtube-write-token.json (chmod 600), separate from the read-only token so neither run disturbs the other.

**Re-consent after 2026-11-03.** `youtube.force-ssl` was added for the comment queue, so a token minted before that
date reads video stats but fails commentThreads.list with 403 insufficientPermissions. `--auth` again once and the
token covers all three jobs. `--scopes` prints what the token on disk actually holds, which is how that 403 is
diagnosed without reading the error body.
"""
import argparse, json, os, re, sys, urllib.error, urllib.parse, urllib.request
from pathlib import Path

CLIENT_SECRET = Path(os.environ.get("YT_CLIENT_SECRET") or Path.home() / ".config" / "shorts" / "google-oauth-client.json").expanduser()
TOKEN_FILE = Path.home() / ".config" / "shorts" / "youtube-write-token.json"
SCOPES = ["https://www.googleapis.com/auth/youtube", "https://www.googleapis.com/auth/youtube.upload",
          # 2026-11-03: commentThreads.list and comments.insert BOTH refuse the plain `youtube` scope with
          # 403 insufficientPermissions. force-ssl is the only scope that reads and writes comments, so the
          # daily comment queue (lib/comment_replies.py) rides this one token: read, reply, cover.
          "https://www.googleapis.com/auth/youtube.force-ssl",
          # 2026-11-07: the posting-time test needed one video's views at 24 hours and nobody had saved
          # them. The Data API only gives lifetime counts; YouTube Analytics gives views per day. Read-only.
          "https://www.googleapis.com/auth/yt-analytics.readonly"]
API = "https://www.googleapis.com/youtube/v3"
ANALYTICS_API = "https://youtubeanalytics.googleapis.com/v2/reports"
UPLOAD_API = "https://www.googleapis.com/upload/youtube/v3"


def token(interactive=False, browser=True, force=False):
    """A write bearer token; the browser consent runs only with interactive=True (the --auth run).
    force=True skips the token on disk, so --auth re-consents even while the old token is still valid
    (otherwise a newly added scope is never granted: the old token just keeps refreshing)."""
    from google.oauth2.credentials import Credentials
    from google.auth.transport.requests import Request
    creds = (Credentials.from_authorized_user_file(str(TOKEN_FILE), SCOPES)
             if TOKEN_FILE.exists() and not force else None)
    if creds and creds.expired and creds.refresh_token:
        try: creds.refresh(Request())
        except Exception as e:
            if not interactive: raise SystemExit(f"yt_write: token refresh failed ({e}); run yt_write.py --auth again")
            creds = None
    if not creds or not creds.valid:
        if not interactive: raise SystemExit(f"yt_write: no usable token at {TOKEN_FILE}; run yt_write.py --auth once")
        from google_auth_oauthlib.flow import InstalledAppFlow
        if not CLIENT_SECRET.is_file():
            raise SystemExit(f"yt_write: no OAuth client secret at {CLIENT_SECRET}: save a Google Desktop client's JSON "
                             "there, or point YT_CLIENT_SECRET at it")
        creds = InstalledAppFlow.from_client_secrets_file(str(CLIENT_SECRET), SCOPES).run_local_server(
            port=0, prompt="consent", access_type="offline", open_browser=browser)
    TOKEN_FILE.parent.mkdir(parents=True, exist_ok=True)
    TOKEN_FILE.write_text(creds.to_json()); TOKEN_FILE.chmod(0o600)
    return creds.token


def call(url, data=None, headers=None, method=None):
    req = urllib.request.Request(url, data=data, headers={"Authorization": f"Bearer {token()}", **(headers or {})},
                                 method=method)
    try:
        with urllib.request.urlopen(req, timeout=120) as r: return json.load(r)
    except urllib.error.HTTPError as e:
        raise SystemExit(f"yt_write: {url.split('?')[0]} -> {e.code} {e.read().decode('utf-8', 'replace')[:600]}")


def video_id(s):
    m = re.search(r"(?:v=|youtu\.be/|shorts/)([\w-]{11})", s)
    return m.group(1) if m else s


def whoami():
    ch = call(f"{API}/channels?part=snippet&mine=true")["items"][0]
    return ch["id"], ch["snippet"]["title"]


def set_cover(video, f):
    f = Path(f).expanduser(); vid = video_id(video)
    if not f.is_file(): raise SystemExit(f"yt_write: {f} not found")
    if f.stat().st_size > 2_000_000: raise SystemExit(f"yt_write: {f.name} is over YouTube's 2 MB cover limit")
    ctype = "image/png" if f.suffix.lower() == ".png" else "image/jpeg"
    r = call(f"{UPLOAD_API}/thumbnails/set?{urllib.parse.urlencode({'videoId': vid, 'uploadType': 'media'})}",
             f.read_bytes(), {"Content-Type": ctype}, "POST")
    best = max(r["items"][0].values(), key=lambda t: t.get("width", 0))
    print(f"cover set on {vid}: {best['url']}")
    return best["url"]


def _raw(url, data=None, headers=None, method=None, timeout=600):
    """call() but the response HEADERS come back too: the resumable upload hands back its session URL in Location."""
    req = urllib.request.Request(url, data=data, headers={"Authorization": f"Bearer {token()}", **(headers or {})},
                                 method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            body = r.read()
            return dict(r.headers), (json.loads(body) if body.strip() else {})
    except urllib.error.HTTPError as e:
        raise SystemExit(f"yt_write: {url.split('?')[0]} -> {e.code} {e.read().decode('utf-8','replace')[:600]}")


def upload(f, title, description, category="22", privacy="private", made_for_kids=False, notify=False, no_gate=None):
    """Upload a video and return its id. Defaults to PRIVATE on purpose.

    2026-11-04: this exists so a day can be covered before anyone sees it. Buffer posts a video public and has no
    thumbnail field at all, so every Buffer day goes live on a frame YouTube picked and gets its real cover minutes
    later (Day 3). Uploading private, setting the cover, then flipping to public closes that window completely.
    Resumable rather than multipart: a 40 MB day in one POST is the kind of thing that fails at 90% on hotel wifi."""
    f = Path(f).expanduser()
    if not f.is_file(): raise SystemExit(f"yt_write: {f} not found")
    # The gate (gate.py, 2026-11-10): no measured and approved pass for this exact file, no upload. Refuses before any
    # network call. --no-gate "reason" overrides and leaves the reason in the gate.json for the route's evidence.
    import gate; gate.clear(f, no_gate, "yt_write", title=title, description=description)
    if privacy not in ("private", "unlisted", "public"): raise SystemExit(f"yt_write: bad privacy {privacy!r}")
    if len(title) > 100: raise SystemExit(f"yt_write: title is {len(title)} chars, YouTube's limit is 100")
    if len(description) > 5000: raise SystemExit(f"yt_write: description is {len(description)} chars, limit is 5000")
    size = f.stat().st_size
    meta = {"snippet": {"title": title, "description": description, "categoryId": str(category)},
            "status": {"privacyStatus": privacy, "embeddable": True, "publicStatsViewable": True, "selfDeclaredMadeForKids": bool(made_for_kids)}}
    q = urllib.parse.urlencode({"uploadType": "resumable", "part": "snippet,status",
                                "notifySubscribers": str(bool(notify)).lower()})
    hdrs, _ = _raw(f"{UPLOAD_API}/videos?{q}", json.dumps(meta).encode(),
                   {"Content-Type": "application/json; charset=UTF-8",
                    "X-Upload-Content-Length": str(size), "X-Upload-Content-Type": "video/*"}, "POST")
    session = hdrs.get("Location") or hdrs.get("location")
    if not session: raise SystemExit("yt_write: YouTube gave no resumable session URL")
    print(f"uploading {f.name} ({size/1048576:.1f} MB) as {privacy} ...")
    _, body = _raw(session, f.read_bytes(), {"Content-Type": "video/*", "Content-Length": str(size)}, "PUT")
    vid = body.get("id")
    if not vid: raise SystemExit(f"yt_write: upload finished with no id: {str(body)[:300]}")
    print(f"uploaded {vid}: https://youtu.be/{vid} ({privacy})")
    gate.mark_posted(f, f"YouTube {vid} ({privacy})")
    return vid


def wait_processed(vid, timeout=900, every=15):
    """Poll until YouTube has processed the upload. A custom thumbnail on a still-processing video is refused or
    silently dropped, so the cover step waits for this. Returns True if it finished, False if it ran out of time."""
    import time
    vid = video_id(vid); waited = 0
    while waited <= timeout:
        r = call(f"{API}/videos?part=status,processingDetails&id={vid}")
        items = r.get("items") or []
        if not items: raise SystemExit(f"yt_write: {vid} not found on this channel")
        st = items[0]["status"]; pd = items[0].get("processingDetails", {})
        up, proc = st.get("uploadStatus"), pd.get("processingStatus")
        if up == "rejected": raise SystemExit(f"yt_write: {vid} rejected ({st.get('rejectionReason')})")
        if up == "failed": raise SystemExit(f"yt_write: {vid} failed ({st.get('failureReason')})")
        if proc == "succeeded" or up == "processed":
            print(f"{vid} processed after {waited}s"); return True
        time.sleep(every); waited += every
    print(f"{vid} still processing after {timeout}s; cover may need a retry")
    return False


def set_privacy(video, status):
    """Flip a video's privacyStatus. The publish half of upload-private-then-publish."""
    if status not in ("private", "unlisted", "public"): raise SystemExit(f"yt_write: bad privacy {status!r}")
    vid = video_id(video)
    # embeddable rides along on every status PUT: a PUT that leaves it out turns embedding OFF (found 2026-11-23,
    # when a month of videos would not play embedded on a site).
    body = json.dumps({"id": vid, "status": {"privacyStatus": status, "embeddable": True, "publicStatsViewable": True}}).encode()
    r = call(f"{API}/videos?part=status", body, {"Content-Type": "application/json"}, "PUT")
    got = r["status"]["privacyStatus"]
    print(f"{vid} is now {got}: https://youtu.be/{vid}")
    return got


def schedule(video, at):
    """Keep a video private and let YouTube flip it public at `at` (ISO 8601 UTC, e.g. 2026-11-06T02:00:00Z).

    2026-11-05: for the posting-time test. Buffer's scheduled path posts a cover-less video, so a scheduled day
    would go live on a frame YouTube picked; this way the cover is on before the publish time arrives."""
    vid = video_id(video)
    body = json.dumps({"id": vid, "status": {"privacyStatus": "private", "publishAt": at, "embeddable": True, "publicStatsViewable": True}}).encode()
    r = call(f"{API}/videos?part=status", body, {"Content-Type": "application/json"}, "PUT")
    print(f"{vid} goes public at {r['status'].get('publishAt')}: https://youtu.be/{vid}")
    return r["status"].get("publishAt")


def snippet(video):
    """A video's current snippet, so an update can change one field and leave the rest standing."""
    vid = video_id(video)
    items = call(f"{API}/videos?part=snippet&id={vid}")["items"]
    if not items: raise SystemExit(f"yt_write: no video {vid} (wrong id, or not on this channel)")
    return vid, items[0]["snippet"]


def set_meta(video, title=None, description=None, category=None):
    """Change a live video's title, description or category in place, with nothing else disturbed.

    videos.update REPLACES the part it is handed and requires both title and categoryId, so sending a lone
    description would blank the title. The current snippet is read first and carried through; tags and the
    language fields ride along for the same reason. Empty strings count as 'not given', so a field is only
    ever changed on purpose."""
    title = title or None
    description = description or None
    if title is None and description is None and category is None:
        raise SystemExit("yt_write: --set-meta needs at least one of --title, --description, --category")
    if title and len(title) > 100: raise SystemExit(f"yt_write: title is {len(title)} chars; YouTube allows 100")
    if description and len(description) > 5000:
        raise SystemExit(f"yt_write: description is {len(description)} chars; YouTube allows 5000")
    vid, was = snippet(video)
    snip = {"title": title or was["title"],
            "description": description if description is not None else was.get("description", ""),
            "categoryId": category or was.get("categoryId", "22")}
    for k in ("tags", "defaultLanguage", "defaultAudioLanguage"):
        if was.get(k): snip[k] = was[k]
    body = json.dumps({"id": vid, "snippet": snip}).encode()
    got = call(f"{API}/videos?part=snippet", body, {"Content-Type": "application/json"}, "PUT")["snippet"]
    for field in ("title", "description", "categoryId"):
        if got.get(field, "") != was.get(field, ""):
            print(f"{vid} {field}: {was.get(field, '')[:60]!r} -> {got.get(field, '')[:60]!r}")
    print(f"https://youtu.be/{vid}")
    return got


def comments(video, limit=100):
    """Every comment thread on a video, newest first: [{id, parent, name, handle, channel_id, text, at, likes}].
    Replies are flattened after their parent, so a thread reads in order. Needs force-ssl (see --scopes)."""
    vid = video_id(video); out = []; page = None
    while True:
        q = {"part": "snippet,replies", "videoId": vid, "maxResults": min(limit, 100),
             "order": "time", "textFormat": "plainText"}
        if page: q["pageToken"] = page
        try:
            t = call(f"{API}/commentThreads?{urllib.parse.urlencode(q)}")
        except SystemExit as e:
            if "commentsDisabled" in str(e): return []          # comments off on this video is a fact, not a failure
            if "insufficientPermissions" in str(e) or "insufficient authentication scopes" in str(e):
                raise SystemExit("yt_write: the token on disk predates the force-ssl scope; run "
                                 "`python3 yt_write.py --auth` once more (see --scopes)")
            raise
        for th in t.get("items", []):
            top = th["snippet"]["topLevelComment"]
            out.append(_comment(top["snippet"], top["id"], None))
            for rep in th.get("replies", {}).get("comments", []):
                out.append(_comment(rep["snippet"], rep["id"], top["id"]))
        page = t.get("nextPageToken")
        if not page or len(out) >= limit: break
    return out


def _comment(s, cid, parent):
    url = s.get("authorChannelUrl") or ""
    return {"id": cid, "parent": parent, "name": s.get("authorDisplayName", ""),
            "handle": url.rsplit("/", 1)[-1] if "/@" in url else "",
            "channel_id": (s.get("authorChannelId") or {}).get("value", ""),
            "text": (s.get("textOriginal") or "").strip(), "at": s.get("publishedAt", ""),
            "likes": int(s.get("likeCount", 0))}


def reply(comment_id, text):
    """Reply to a comment as the channel. comments.insert wants the TOP-LEVEL comment id as parentId:
    replying to a reply still threads under its parent, which is what YouTube's own UI does."""
    text = (text or "").strip()
    if not text: raise SystemExit("yt_write: refusing to post an empty reply")
    body = json.dumps({"snippet": {"parentId": comment_id, "textOriginal": text}}).encode()
    r = call(f"{API}/comments?part=snippet", body, {"Content-Type": "application/json"}, "POST")
    return r["id"]


def daily_views(video, start, end):
    """Views, likes, comments per day for one video, from YouTube Analytics (yt-analytics.readonly).
    Days are the channel's reporting days (Pacific time), and the last day or two can lag."""
    q = {"ids": "channel==MINE", "startDate": start, "endDate": end, "dimensions": "day",
         "metrics": "views,likes,comments", "filters": f"video=={video_id(video)}", "sort": "day"}
    r = call(f"{ANALYTICS_API}?{urllib.parse.urlencode(q)}")
    return [dict(zip([h["name"] for h in r["columnHeaders"]], row)) for row in r.get("rows", [])]


_SCOPES_SEEN = {}


def scopes(refresh=False):
    """What the token actually HOLDS, asked of Google, not read off the disk.

    2026-11-03, found the hard way: google-auth writes the scopes the code REQUESTED
    into the token file when it saves, not the ones the user granted. So adding
    force-ssl to SCOPES above made the file claim force-ssl while every comments call
    still 403'd. The file is not evidence. tokeninfo is: it answers for the live
    access token. A network failure returns [] (unknown), never a false yes."""
    if not TOKEN_FILE.exists(): return []
    if not refresh and "v" in _SCOPES_SEEN: return _SCOPES_SEEN["v"]
    try:
        tok = token()
        with urllib.request.urlopen(
                "https://oauth2.googleapis.com/tokeninfo?" + urllib.parse.urlencode({"access_token": tok}),
                timeout=20) as r:
            got = (json.load(r).get("scope") or "").split()
    except (urllib.error.URLError, urllib.error.HTTPError, SystemExit, OSError, ValueError):
        got = []
    _SCOPES_SEEN["v"] = got
    return got


def main():
    a = argparse.ArgumentParser(description="Write access to JC's YouTube channel.")
    a.add_argument("--auth", action="store_true"); a.add_argument("--whoami", action="store_true")
    a.add_argument("--no-browser", action="store_true", help="print the consent URL to open in a private window")
    a.add_argument("--cover", nargs=2, metavar=("VIDEO", "FILE"))
    a.add_argument("--comments", metavar="VIDEO")
    a.add_argument("--reply", nargs=2, metavar=("COMMENT_ID", "TEXT"))
    a.add_argument("--scopes", action="store_true", help="what the token on disk holds")
    a.add_argument("--upload", metavar="FILE", help="upload a video (private by default), then optionally cover it")
    a.add_argument("--title", default=""); a.add_argument("--description", default="")
    a.add_argument("--category", default=None, help="27 Education, 22 People and Blogs (default)")
    a.add_argument("--privacy", default="private", choices=["private", "unlisted", "public"],
                   help="with --upload; private is the point, so the cover lands before anyone sees it")
    a.add_argument("--thumb", metavar="FILE", help="with --upload: wait for processing, then set this cover")
    a.add_argument("--notify", action="store_true", help="with --upload: notify subscribers (off by default)")
    a.add_argument("--no-gate", metavar="REASON", help="with --upload: upload without a gate pass; the reason goes on the record")
    a.add_argument("--publish", metavar="VIDEO", help="flip a video to public")
    a.add_argument("--publish-at", metavar="ISO8601",
                   help="with --upload (or --schedule VIDEO): stay private, go public at this UTC time")
    a.add_argument("--schedule", metavar="VIDEO", help="give an uploaded private video a --publish-at time")
    a.add_argument("--set-privacy", nargs=2, metavar=("VIDEO", "STATUS"))
    a.add_argument("--set-meta", metavar="VIDEO",
                   help="change a live video's --title / --description / --category; omitted fields are left alone")
    a.add_argument("--daily", metavar="VIDEO", help="views / likes / comments per day (YouTube Analytics)")
    a.add_argument("--start", help="with --daily: YYYY-MM-DD (default 30 days ago)")
    a.add_argument("--end", help="with --daily: YYYY-MM-DD (default today)")
    a = a.parse_args()
    if a.auth:
        token(interactive=True, browser=not a.no_browser, force=True); cid, name = whoami()
        print(f"write token saved; channel {name} ({cid})")
    elif a.daily:
        import datetime as dt
        end = a.end or dt.date.today().isoformat()
        start = a.start or (dt.date.today() - dt.timedelta(days=30)).isoformat()
        rows = daily_views(a.daily, start, end)
        print(f"{video_id(a.daily)}  {start} to {end}  ({len(rows)} day(s) with data)")
        for r in rows: print(f"  {r['day']}  views {r['views']:>6}  likes {r['likes']:>4}  comments {r['comments']:>3}")
    elif a.whoami:
        cid, name = whoami(); print(f"{name} ({cid})")
    elif a.upload:
        if not a.title: raise SystemExit("yt_write: --upload needs --title")
        vid = upload(a.upload, a.title, a.description, a.category or "22", a.privacy, notify=a.notify, no_gate=a.no_gate)
        if a.thumb:
            wait_processed(vid)
            set_cover(vid, a.thumb)
        if a.publish_at:
            schedule(vid, a.publish_at)
        else:
            print(f"\nreview it, then publish:\n  python3 yt_write.py --publish {vid}")
    elif a.schedule:
        if not a.publish_at: raise SystemExit("yt_write: --schedule needs --publish-at")
        schedule(a.schedule, a.publish_at)
    elif a.publish:
        set_privacy(a.publish, "public")
    elif a.set_privacy:
        set_privacy(*a.set_privacy)
    elif a.set_meta:
        set_meta(a.set_meta, a.title, a.description, a.category)
    elif a.cover:
        set_cover(*a.cover)
    elif a.comments:
        cs = comments(a.comments)
        print(f"{len(cs)} comment(s) on {video_id(a.comments)}")
        for c in cs:
            print(f"  {'  reply ' if c['parent'] else ''}{c['at'][:16]}  {c['name']}  {c['text'][:100]!r}  [{c['id']}]")
    elif a.reply:
        print(f"replied: {reply(*a.reply)}")
    elif a.scopes:
        have = scopes()
        print("\n".join(have) if have else f"no token at {TOKEN_FILE}")
        if "https://www.googleapis.com/auth/youtube.force-ssl" not in have:
            print("\nMISSING youtube.force-ssl: comments cannot be read or posted. Run --auth once more.")
        if have and "https://www.googleapis.com/auth/yt-analytics.readonly" not in have:
            print("\nMISSING yt-analytics.readonly: --daily cannot read views per day. Run --auth once more.")
    else:
        sys.exit(a.print_usage())


if __name__ == "__main__":
    main()
