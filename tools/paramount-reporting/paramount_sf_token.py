#!/usr/bin/env python3
"""
paramount_sf_token.py — ONE-TIME: mint a ShareFile refresh token for the
"Paramount Reporting GH" API key.

Run this on your own machine (where Python can reach ShareFile — the same place
Triad runs). It does the browser authorize dance once (your 2FA happens here,
this one time), then prints the refresh token to copy into the GitHub secret
SF_REFRESH_TOKEN. It writes NO files and does not touch your Triad setup.

    python paramount_sf_token.py
"""
import urllib.parse, requests

SUB = "schumacher"
REDIRECT = "https://secure.sharefile.com/oauth/oauthcomplete.aspx"

cid = input("Paramount Reporting GH  Client Id: ").strip()
sec = input("Paramount Reporting GH  Client Secret: ").strip()

auth_url = "https://schumacher.sharefile.com/oauth/authorize?" + urllib.parse.urlencode(
    {"response_type": "code", "client_id": cid, "redirect_uri": REDIRECT})

print("\n1) Open this URL in your browser, sign in (do your 2FA if asked), and approve:\n")
print("   " + auth_url + "\n")
print("2) You'll land on a ShareFile 'oauthcomplete' page. Copy the FULL address-bar URL.\n")
pasted = input("3) Paste that URL here and press Enter:\n> ").strip()

code = urllib.parse.parse_qs(urllib.parse.urlparse(pasted).query).get("code", [None])[0]
if not code:
    raise SystemExit("No ?code= found in that URL — re-run and recopy the whole address bar.")

r = requests.post(f"https://{SUB}.sf-api.com/oauth/token", data={
    "grant_type": "authorization_code", "client_id": cid, "client_secret": sec,
    "code": code, "redirect_uri": REDIRECT}, timeout=30)
if r.status_code != 200:
    raise SystemExit(f"Token exchange failed ({r.status_code}): {r.text[:400]}")

tok = r.json()
rt = tok.get("refresh_token")
if not rt:
    raise SystemExit(f"No refresh_token in response: {tok}")

print("\n" + "=" * 70)
print("SUCCESS. Copy this value into the GitHub secret  SF_REFRESH_TOKEN :\n")
print(rt)
print("=" * 70)
print("\n(That's the only thing you need from this. Nothing was saved to disk.)")
