"""Weekly YouTube pack while youtube.mode == "manual" (before the Google API audit passes).

Renders the approved episodes that fill the next 7 days of YouTube slots and publishes them as one
GitHub release: each MP4 plus its title, description, tags and suggested date/time. You schedule them in
YouTube Studio (Create > Upload > Schedule), which takes about 5 minutes for a week.
"""
import argparse, os, sys
import requests
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C


def gh(method, url, **kw):
    h = {"Authorization": f"Bearer {os.environ['GITHUB_TOKEN']}", "Accept": "application/vnd.github+json"}
    h.update(kw.pop("headers", {}))
    r = requests.request(method, url, headers=h, timeout=300, **kw)
    if r.status_code >= 400:
        raise RuntimeError(f"GitHub {r.status_code}: {r.text[:300]}")
    return r.json()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=7)
    ap.add_argument("--models", default=os.path.join(C.ROOT, "models"))
    ap.add_argument("--out", default=os.path.join(C.ROOT, "out"))
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    chans, _ = C.channels()
    st = C.load_state()
    t = C.now()
    items = []
    for cid, c in chans.items():
        if c["youtube"].get("mode") != "manual":
            continue
        q = C.queue(cid, "youtube", st)
        for slot, ep in zip(C.slots(c, t, a.days), q):
            mp4, _ = C.render(ep, a.models, a.out)
            items.append((slot, c, ep, mp4))
    items.sort(key=lambda x: x[0])
    if not items:
        print("nothing to pack")
        return
    tag = f"youtube-pack-{t.date().isoformat()}"
    lines = [f"Schedule each video in YouTube Studio at the time shown ({C.channels()[1].get('timezone', 'UTC')}).", ""]
    for slot, c, ep, mp4 in items:
        m = C.youtube_meta(ep, c)
        lines += [f"## {slot:%a %d %b %H:%M} · {c['name']}", f"File: `{c['id']}-{ep['slug']}.mp4`", "",
                  "**Title**", "```", m["title"], "```", "**Description**", "```", m["description"], "```",
                  "**Tags**", "```", ", ".join(m["tags"]), "```", ""]
    notes = "\n".join(lines)
    if a.dry_run:
        print(notes)
        return
    repo = os.environ["GITHUB_REPOSITORY"]
    rel = gh("POST", f"https://api.github.com/repos/{repo}/releases",
             json={"tag_name": tag, "name": f"YouTube pack {t:%d %b %Y}", "body": notes[:120000], "prerelease": True})
    for slot, c, ep, mp4 in items:
        with open(mp4, "rb") as f:
            gh("POST", f"https://uploads.github.com/repos/{repo}/releases/{rel['id']}/assets",
               params={"name": f"{c['id']}-{ep['slug']}.mp4"}, headers={"Content-Type": "video/mp4"}, data=f)
        C.mark(st, ep, "youtube", {"manual_pack": tag, "scheduled_for": slot.isoformat(timespec="minutes"),
                                    "url": rel["html_url"]})
    C.save_state(st)
    print("pack:", rel["html_url"])
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        open(os.environ["GITHUB_STEP_SUMMARY"], "a").write(f"YouTube pack ready: {rel['html_url']}\n")


if __name__ == "__main__":
    main()
