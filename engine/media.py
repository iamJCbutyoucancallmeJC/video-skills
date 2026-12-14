"""media.py: the one place the shorts engine turns a media path into a file (2026-10-31, after the carousel mix-up).

Every script (shorts, assemble, carousel, bumper) asks here; none builds a ~/Movies path of its own.

The media root comes from ~/.config/shorts/media-root, else ~/Movies/shorts. The file holds one bare path (the root)
and, optionally, one "PROPERTY = PATH" line per property that lives somewhere else (a client's own volume):

  /Volumes/Studio
  client-acme = /Volumes/Client-acme

Data files store paths relative to the root, first component the property: "jc/src/interview-2025-10-17.mp4",
"fonts/Lora.ttf". path() turns those into files; rel() turns a file back into that form for storing. Absolute and ~
paths still load (doctor lists them).

Guard: a root on /Volumes/<name> that is not mounted stops every command. Without it, mkdir(parents=True) on a missing
/Volumes/Studio/... would make a folder of that name on the internal disk and renders would land there unseen. The
Mac mini takes 3 to 6 minutes to mount a USB drive, so "not mounted" right after plugging in is normal.
"""
import os, time
from pathlib import Path

CONFIG = Path.home() / ".config/shorts/media-root"
DEFAULT = Path.home() / "Movies/shorts"
KINDS = ("src", "gen", "tmp", "frames", "transcripts", "out")


def _config():
    root, props = DEFAULT, {}
    if CONFIG.is_file():
        for line in CONFIG.read_text().splitlines():
            line = line.split("#", 1)[0].strip()
            if not line: continue
            if "=" in line:
                k, v = (x.strip() for x in line.split("=", 1)); props[k] = Path(os.path.expanduser(v))
            else:
                root = Path(os.path.expanduser(line))
    return root, props


def guard(p):
    """Stop if p sits on a /Volumes drive that is not mounted, or the root itself is missing."""
    parts = Path(p).parts
    if len(parts) >= 3 and parts[1] == "Volumes":
        vol = Path("/", parts[1], parts[2])
        if not os.path.ismount(vol):
            raise SystemExit(f"media: {vol} is not mounted. Plug the drive in (a USB drive can take 3 to 6 minutes to "
                             f"show up on the Mac mini) and run again; nothing was read or written.")
    return Path(p)


def root():
    r = guard(_config()[0])
    if not r.is_dir(): raise SystemExit(f"media: the media root {r} does not exist (set it in {CONFIG})")
    return r


def prop_dir(prop):
    """The property's folder: its own mapped root, else root()/prop."""
    m = _config()[1]
    if prop in m:
        d = guard(m[prop])
        if not d.is_dir(): raise SystemExit(f"media: {prop} maps to {d}, which does not exist")
        return d
    return root() / prop


def dirs(prop):
    """{kind: folder} for the property, created on first use (only under a root that exists)."""
    base = prop_dir(prop); d = {k: base / k for k in KINDS}
    for p in d.values(): p.mkdir(parents=True, exist_ok=True)
    return d


def path(s):
    """A stored path (relative, ~ or absolute) as a file Path."""
    s = str(s)
    if s.startswith("~") or s.startswith("/"): return guard(Path(os.path.expanduser(s)))
    first, _, rest = s.partition("/")
    m = _config()[1]
    return (prop_dir(first) / rest) if first in m else root() / s


def rel(p):
    """The stored form of a file: relative to its property's mapped root or the media root; absolute if outside both."""
    p = Path(os.path.expanduser(str(p))).absolute()
    for prop, d in _config()[1].items():
        if p.is_relative_to(d): return f"{prop}/{p.relative_to(d)}"
    r = _config()[0]
    return str(p.relative_to(r)) if p.is_relative_to(r) else str(p)


def stamp(p):
    """What a render read: the stored path, size and modified time, so a stale input shows on the page."""
    f = path(p); st = f.stat()
    return {"path": rel(f), "bytes": st.st_size, "modified": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(st.st_mtime))}
