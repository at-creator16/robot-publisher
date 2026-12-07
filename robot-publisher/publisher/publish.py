"""Post the next approved episode for each channel that is due (run hourly by GitHub Actions).

An episode is "approved" once it is on main (its pull request was merged).
  python publisher/publish.py                       # post whatever is due now
  python publisher/publish.py --channel tre --now   # ignore the schedule, post tre's next episode
  python publisher/publish.py --episode tre/microwave --now --dry-run
"""
import argparse, os, sys, traceback
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C


def enabled_platforms(c):
    p = []
    ig = c.get("instagram", {})
    if ig.get("enabled") and C.secret(ig["user_id_secret"]) and C.secret(ig["token_secret"]) and C.secret("S3_BUCKET"):
        p.append("instagram")
    yt = c.get("youtube", {})
    if yt.get("mode") == "api" and C.secret(yt["secret"]) and C.secret("YT_CLIENT_ID"):
        p.append("youtube")
    return p


def post(ep, c, platform, mp4, info, dry):
    if dry:
        return {"dry_run": True}
    if platform == "instagram":
        import instagram, storage
        ig = c["instagram"]
        with storage.TempLink(mp4) as url:
            return instagram.publish_reel(C.secret(ig["user_id_secret"]), C.secret(ig["token_secret"]), url,
                                          C.caption_for(ep, c), thumb_offset_ms=info.get("cover_time", 1.5) * 1000)
    if platform == "youtube":
        import youtube
        return youtube.upload(mp4, C.youtube_meta(ep, c), C.secret(c["youtube"]["secret"]))
    raise ValueError(platform)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--channel")
    ap.add_argument("--episode", help="channel/slug")
    ap.add_argument("--now", action="store_true", help="ignore the posting schedule")
    ap.add_argument("--dry-run", action="store_true", help="render and pick, but do not upload or record")
    ap.add_argument("--youtube-test", action="store_true",
                    help="upload the chosen episode to YouTube as PRIVATE with a TEST title, record nothing")
    ap.add_argument("--models", default=os.path.join(C.ROOT, "models"))
    ap.add_argument("--out", default=os.path.join(C.ROOT, "out"))
    a = ap.parse_args()

    chans, _ = C.channels()
    st = C.load_state()
    failures, summary = 0, []
    if a.youtube_test:
        import youtube
        cid = (a.episode or "").split("/")[0] or a.channel or "tre"
        c = chans[cid]
        ep = next(e for e in C.episodes(cid) if a.episode is None or e["_key"] == a.episode)
        mp4, _ = C.render(ep, a.models, a.out)
        meta = C.youtube_meta(ep, c)
        meta["title"] = ("TEST upload, delete me: " + meta["title"])[:100]
        res = youtube.upload(mp4, meta, C.secret(c["youtube"]["secret"]), privacy="private")
        msg = f"YouTube test upload OK: {res['url']} (private; delete it in YouTube Studio)"
        print(msg)
        if os.environ.get("GITHUB_STEP_SUMMARY"):
            open(os.environ["GITHUB_STEP_SUMMARY"], "a").write(msg + "\n")
        return
    t = C.now()
    for cid, c in chans.items():
        if a.channel and cid != a.channel:
            continue
        if a.episode and not a.episode.startswith(cid + "/"):
            continue
        if not a.now and not C.due(c, st, t):
            continue
        plats = enabled_platforms(c) if not a.dry_run else ["instagram", "youtube"]
        if not plats:
            summary.append(f"{cid}: no platform enabled yet (secrets missing or YouTube in manual mode)")
            continue
        cands = [e for e in C.episodes(cid) if (a.episode is None or e["_key"] == a.episode)]
        if a.episode is None:
            cands = [e for e in cands if any(e in C.queue(cid, p, st) for p in plats)]
        if not cands:
            summary.append(f"{cid}: queue empty, nothing approved to post")
            continue
        ep = cands[0]
        mp4, info = C.render(ep, a.models, a.out)
        posted = False
        for p in plats:
            if C.done(st, ep, p) and not a.dry_run:
                continue
            try:
                res = post(ep, c, p, mp4, info, a.dry_run)
                res["at"] = t.isoformat(timespec="minutes")
                if not a.dry_run:
                    C.mark(st, ep, p, res)
                posted = True
                summary.append(f"{ep['_key']} -> {p}: {res.get('url', res)}")
            except Exception as e:
                failures += 1
                traceback.print_exc()
                summary.append(f"{ep['_key']} -> {p}: FAILED {e}")
        if posted and not a.dry_run:
            st["last_post"][cid] = t.date().isoformat()
    if not a.dry_run:
        C.save_state(st)
    report = "\n".join(summary) or "nothing due"
    print(report)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a") as f:
            f.write("### Publish run\n\n```\n" + report + "\n```\n")
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
