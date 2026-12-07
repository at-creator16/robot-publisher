"""Checks which secrets are present and whether each credential works. Prints names and results only, never values."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import requests
import common as C

NAMES = ["YT_CLIENT_ID", "YT_CLIENT_SECRET", "YT_REFRESH_TOKEN_TRE", "YT_REFRESH_TOKEN_BIP",
         "IG_USER_ID_TRE", "IG_TOKEN_TRE", "IG_USER_ID_BIP", "IG_TOKEN_BIP",
         "S3_ENDPOINT", "S3_BUCKET", "S3_KEY_ID", "S3_SECRET", "SECRETS_PAT"]
lines = ["| Secret | Present |", "| --- | --- |"] + [f"| {n} | {'yes' if C.secret(n) else 'no'} |" for n in NAMES]
checks = []

if C.secret("YT_CLIENT_ID") and C.secret("YT_CLIENT_SECRET"):
    r = requests.post("https://oauth2.googleapis.com/token", data={
        "client_id": C.secret("YT_CLIENT_ID"), "client_secret": C.secret("YT_CLIENT_SECRET"),
        "grant_type": "refresh_token", "refresh_token": "invalid"}, timeout=30)
    err = r.json().get("error")
    checks.append(f"YouTube client ID/secret: {'OK' if err == 'invalid_grant' else 'PROBLEM (' + str(err) + ')'}")
for cid in ("TRE", "BIP"):
    rt = C.secret(f"YT_REFRESH_TOKEN_{cid}")
    if rt and C.secret("YT_CLIENT_ID"):
        try:
            import youtube
            tok = youtube.access_token(rt)
            j = requests.get("https://www.googleapis.com/youtube/v3/channels", params={"part": "snippet", "mine": "true"},
                             headers={"Authorization": f"Bearer {tok}"}, timeout=30).json()
            names = [i["snippet"]["title"] for i in j.get("items", [])]
            checks.append(f"YouTube token {cid}: {'OK, channel ' + ', '.join(names) if names else 'PROBLEM, no channel linked'}")
        except Exception as e:
            checks.append(f"YouTube token {cid}: PROBLEM ({str(e)[:120]})")
    uid, tok = C.secret(f"IG_USER_ID_{cid}"), C.secret(f"IG_TOKEN_{cid}")
    if tok:
        r = requests.get("https://graph.instagram.com/me", params={"fields": "user_id,username,account_type", "access_token": tok}, timeout=30)
        j = r.json()
        if r.ok:
            match = "" if not uid else (" (ID matches)" if str(j.get("user_id")) == uid or str(j.get("id")) == uid else f" (ID MISMATCH: token belongs to {j.get('user_id')})")
            checks.append(f"Instagram {cid}: OK, @{j.get('username')} {j.get('account_type', '')}{match}")
        else:
            checks.append(f"Instagram {cid}: PROBLEM ({j.get('error', {}).get('message', r.text)[:120]})")
if C.secret("S3_BUCKET"):
    try:
        import boto3
        from botocore.config import Config
        s3 = boto3.client("s3", endpoint_url=C.secret("S3_ENDPOINT"), aws_access_key_id=C.secret("S3_KEY_ID"),
                          aws_secret_access_key=C.secret("S3_SECRET"), config=Config(signature_version="s3v4"))
        s3.put_object(Bucket=C.secret("S3_BUCKET"), Key="tmp/check.txt", Body=b"ok")
        s3.delete_object(Bucket=C.secret("S3_BUCKET"), Key="tmp/check.txt")
        checks.append("Storage bucket: OK (write + delete)")
    except Exception as e:
        checks.append(f"Storage bucket: PROBLEM ({str(e)[:120]})")

report = "\n".join(lines) + "\n\n" + ("\n".join("- " + c for c in checks) or "- nothing to test yet")
print(report)
if os.environ.get("GITHUB_STEP_SUMMARY"):
    open(os.environ["GITHUB_STEP_SUMMARY"], "a").write("### Setup check\n\n" + report + "\n")
