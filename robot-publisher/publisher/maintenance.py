"""Weekly upkeep: renew Instagram tokens (they expire after 60 days) and collect stats.

Token renewal writes the new token back into the repo's encrypted Actions secrets using SECRETS_PAT
(a fine-grained token limited to this repo with Secrets: read/write).
"""
import base64, datetime as dt, json, os, sys
import requests
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C
import instagram


def put_secret(name, value):
    repo, pat = os.environ["GITHUB_REPOSITORY"], os.environ["SECRETS_PAT"]
    from nacl import encoding, public
    h = {"Authorization": f"Bearer {pat}", "Accept": "application/vnd.github+json"}
    k = requests.get(f"https://api.github.com/repos/{repo}/actions/secrets/public-key", headers=h, timeout=30)
    k.raise_for_status(); k = k.json()
    box = public.SealedBox(public.PublicKey(k["key"].encode(), encoding.Base64Encoder()))
    enc = base64.b64encode(box.encrypt(value.encode())).decode()
    r = requests.put(f"https://api.github.com/repos/{repo}/actions/secrets/{name}", headers=h,
                     json={"encrypted_value": enc, "key_id": k["key_id"]}, timeout=30)
    r.raise_for_status()


def refresh_tokens():
    chans, _ = C.channels()
    for cid, c in chans.items():
        name = c["instagram"]["token_secret"]
        tok = C.secret(name)
        if not tok:
            print(f"{cid}: no Instagram token yet")
            continue
        if not C.secret("SECRETS_PAT"):
            print(f"{cid}: SECRETS_PAT missing, cannot store a renewed token")
            continue
        new, exp = instagram.refresh_token(tok)
        put_secret(name, new)
        print(f"{cid}: Instagram token renewed, valid {int(exp or 0) // 86400} days")


def collect_stats():
    chans, _ = C.channels()
    st = C.load_state()
    out_p = os.path.join(C.ROOT, "state", "stats.json")
    stats = json.load(open(out_p)) if os.path.exists(out_p) else {}
    day = dt.date.today().isoformat()
    for key, rec in st["episodes"].items():
        cid = key.split("/")[0]
        c = chans.get(cid)
        if not c:
            continue
        ig = rec.get("instagram")
        tok = C.secret(c["instagram"]["token_secret"])
        if ig and ig.get("id") and tok:
            stats.setdefault(key, {}).setdefault("instagram", {})[day] = instagram.insights(ig["id"], tok)
    yt_ids = {}
    for key, rec in st["episodes"].items():
        y = rec.get("youtube", {})
        if y.get("id"):
            yt_ids.setdefault(key.split("/")[0], []).append((key, y["id"]))
    for cid, pairs in yt_ids.items():
        tok = C.secret(chans[cid]["youtube"]["secret"])
        if not tok:
            continue
        import youtube
        s = youtube.stats([v for _, v in pairs], tok)
        for key, vid in pairs:
            if vid in s:
                stats.setdefault(key, {}).setdefault("youtube", {})[day] = s[vid]
    with open(out_p, "w") as f:
        json.dump(stats, f, indent=1, sort_keys=True)
    print(f"stats saved for {len(stats)} episodes")


if __name__ == "__main__":
    ok = True
    for step in (refresh_tokens, collect_stats):
        try:
            step()
        except Exception as e:
            ok = False
            print(f"{step.__name__} failed: {e}")
    sys.exit(0 if ok else 1)
