"""YouTube upload via the Data API v3 (resumable upload) using a refresh token with youtube.upload scope.

Only use with channels.json youtube.mode == "api" AFTER the Google API audit passes:
uploads from an unaudited project are locked private permanently.
"""
import json, os
import requests

TOKEN_URL = "https://oauth2.googleapis.com/token"
UPLOAD_URL = "https://www.googleapis.com/upload/youtube/v3/videos"


def access_token(refresh_token):
    r = requests.post(TOKEN_URL, data={
        "client_id": os.environ["YT_CLIENT_ID"], "client_secret": os.environ["YT_CLIENT_SECRET"],
        "refresh_token": refresh_token, "grant_type": "refresh_token"}, timeout=30)
    r.raise_for_status()
    return r.json()["access_token"]


def upload(mp4, meta, refresh_token, privacy="public"):
    tok = access_token(refresh_token)
    body = {
        "snippet": {"title": meta["title"], "description": meta["description"], "tags": meta["tags"],
                    "categoryId": meta["category_id"], "defaultLanguage": "en", "defaultAudioLanguage": "en"},
        "status": {"privacyStatus": privacy, "selfDeclaredMadeForKids": False, "embeddable": True},
    }
    size = os.path.getsize(mp4)
    init = requests.post(UPLOAD_URL, params={"uploadType": "resumable", "part": "snippet,status"},
                         headers={"Authorization": f"Bearer {tok}", "Content-Type": "application/json",
                                  "X-Upload-Content-Type": "video/mp4", "X-Upload-Content-Length": str(size)},
                         data=json.dumps(body), timeout=60)
    init.raise_for_status()
    loc = init.headers["Location"]
    with open(mp4, "rb") as f:
        r = requests.put(loc, headers={"Authorization": f"Bearer {tok}", "Content-Type": "video/mp4",
                                       "Content-Length": str(size)}, data=f, timeout=600)
    r.raise_for_status()
    vid = r.json()["id"]
    return {"id": vid, "url": f"https://youtube.com/shorts/{vid}", "privacy": r.json()["status"]["privacyStatus"]}


def stats(video_ids, refresh_token):
    if not video_ids:
        return {}
    tok = access_token(refresh_token)
    out = {}
    for i in range(0, len(video_ids), 50):
        r = requests.get("https://www.googleapis.com/youtube/v3/videos",
                         params={"part": "statistics", "id": ",".join(video_ids[i:i + 50])},
                         headers={"Authorization": f"Bearer {tok}"}, timeout=30)
        r.raise_for_status()
        for it in r.json().get("items", []):
            out[it["id"]] = {k: int(v) for k, v in it["statistics"].items()}
    return out
