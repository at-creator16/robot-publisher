"""Instagram Reels publishing via "Instagram API with Instagram login" (graph.instagram.com).

That API only accepts a public video_url, so the caller first puts the file in a private bucket and
passes a short-lived presigned link (see storage.py).
"""
import time
import requests

GRAPH = "https://graph.instagram.com"


def _check(r):
    if r.status_code >= 400:
        raise RuntimeError(f"Instagram API {r.status_code}: {r.text[:500]}")
    return r.json()


def publish_reel(user_id, token, video_url, caption, thumb_offset_ms=1500, timeout_s=600):
    c = _check(requests.post(f"{GRAPH}/{user_id}/media", data={
        "media_type": "REELS", "video_url": video_url, "caption": caption,
        "share_to_feed": "true", "thumb_offset": str(int(thumb_offset_ms)), "access_token": token}, timeout=60))
    cid = c["id"]
    t0 = time.time()
    while True:
        s = _check(requests.get(f"{GRAPH}/{cid}", params={"fields": "status_code,status", "access_token": token}, timeout=30))
        code = s.get("status_code")
        if code == "FINISHED":
            break
        if code in ("ERROR", "EXPIRED"):
            raise RuntimeError(f"Instagram processing failed: {s}")
        if time.time() - t0 > timeout_s:
            raise RuntimeError(f"Instagram processing timed out: {s}")
        time.sleep(10)
    m = _check(requests.post(f"{GRAPH}/{user_id}/media_publish", data={"creation_id": cid, "access_token": token}, timeout=60))
    mid = m["id"]
    info = _check(requests.get(f"{GRAPH}/{mid}", params={"fields": "permalink", "access_token": token}, timeout=30))
    return {"id": mid, "url": info.get("permalink")}


def refresh_token(token):
    r = _check(requests.get(f"{GRAPH}/refresh_access_token",
                            params={"grant_type": "ig_refresh_token", "access_token": token}, timeout=30))
    return r["access_token"], r.get("expires_in")


def insights(media_id, token):
    r = requests.get(f"{GRAPH}/{media_id}/insights",
                     params={"metric": "views,reach,likes,comments,shares,saved", "access_token": token}, timeout=30)
    if r.status_code >= 400:
        return {"error": r.text[:200]}
    return {m["name"]: (m.get("values") or [{}])[0].get("value", m.get("total_value", {}).get("value"))
            for m in r.json().get("data", [])}
