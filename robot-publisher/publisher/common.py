"""Shared helpers: channel config, episode queue, publish state, schedule."""
import datetime as dt
import json, os, subprocess, sys
from zoneinfo import ZoneInfo

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STATE = os.path.join(ROOT, "state", "published.json")
DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]


def channels():
    cfg = json.load(open(os.path.join(ROOT, "channels.json")))
    settings = cfg.pop("_settings", {})
    for cid, c in cfg.items():
        c["id"] = cid
    return cfg, settings


def tz():
    return ZoneInfo(channels()[1].get("timezone", "UTC"))


def now():
    return dt.datetime.now(tz())


def load_state():
    if os.path.exists(STATE):
        return json.load(open(STATE))
    return {"episodes": {}, "last_post": {}}


def save_state(st):
    os.makedirs(os.path.dirname(STATE), exist_ok=True)
    with open(STATE, "w") as f:
        json.dump(st, f, indent=1, sort_keys=True)


def episodes(cid):
    """All episodes of a channel on this branch, in queue order (created, then slug)."""
    base = os.path.join(ROOT, "episodes", cid)
    out = []
    if not os.path.isdir(base):
        return out
    for slug in os.listdir(base):
        p = os.path.join(base, slug, "episode.json")
        if os.path.exists(p):
            ep = json.load(open(p))
            ep["_dir"] = os.path.join(base, slug)
            ep["_key"] = f"{cid}/{slug}"
            out.append(ep)
    out.sort(key=lambda e: (e.get("created", "0000"), e["slug"]))
    return out


def done(st, ep, platform):
    return platform in st["episodes"].get(ep["_key"], {})


def mark(st, ep, platform, info):
    st["episodes"].setdefault(ep["_key"], {})[platform] = info


def queue(cid, platform, st):
    today = now().date().isoformat()
    return [e for e in episodes(cid)
            if not done(st, e, platform) and e.get("hold") is not True
            and e.get("not_before", "0000") <= today]


def slots(c, start, days=7):
    """Upcoming posting datetimes for channel c over the next `days` days."""
    hh, mm = map(int, c["schedule"]["time"].split(":"))
    out = []
    for i in range(days + 1):
        d = (start + dt.timedelta(days=i)).replace(hour=hh, minute=mm, second=0, microsecond=0)
        if DAYS[d.weekday()] in c["schedule"]["days"] and d > start:
            out.append(d)
    return out


def due(c, st, t=None):
    """True if channel c should post now: a posting day, past posting time, nothing posted yet today."""
    t = t or now()
    if DAYS[t.weekday()] not in c["schedule"]["days"]:
        return False
    hh, mm = map(int, c["schedule"]["time"].split(":"))
    if (t.hour, t.minute) < (hh, mm):
        return False
    return st["last_post"].get(c["id"]) != t.date().isoformat()


def render(ep, models, out):
    """Render an episode (skips if already rendered in this job). Returns (mp4, render_info)."""
    rdir = os.path.join(out, f"{ep['channel']}-{ep['slug']}")
    info_p = os.path.join(rdir, "render.json")
    if not os.path.exists(info_p):
        subprocess.run([sys.executable, os.path.join(ROOT, "studio", "render.py"), ep["_dir"],
                        "--models", models, "--out", out], check=True)
    info = json.load(open(info_p))
    return info["mp4"], info


def secret(name):
    v = os.environ.get(name, "").strip()
    return v or None


def caption_for(ep, c):
    ig = ep.get("publish", {}).get("instagram", {})
    cap = ig.get("caption") or ep["title"].title()
    return cap


def youtube_meta(ep, c):
    yt = ep.get("publish", {}).get("youtube", {})
    title = yt.get("title") or ep["title"].title()
    if "#shorts" not in title.lower() and len(title) <= 90:
        title += " #shorts"
    desc = yt.get("description", "")
    if ep.get("sources"):
        desc += "\n\nSources:\n" + "\n".join(ep["sources"])
    return {"title": title[:100], "description": desc[:4900], "tags": yt.get("tags", []),
            "category_id": c["youtube"].get("category_id", "27")}
