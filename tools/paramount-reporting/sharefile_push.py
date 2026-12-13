#!/usr/bin/env python3
"""
sharefile_push.py — upload the Paramount reporting files to ShareFile.

Auth: OAuth2 password grant with the "Paramount Reporting" API key, signing in
as the configured ShareFile user. Then upload each file into the target folder
(found by path), overwriting in place so ShareFile versions it and the team
always sees the newest.

All inputs come from environment variables (set as GitHub Actions secrets) —
nothing is hardcoded:
  SF_CLIENT_ID       the Paramount Reporting API key client id
  SF_CLIENT_SECRET   its client secret
  SF_USERNAME        the ShareFile login the push acts as (email)
  SF_PASSWORD        that login's ShareFile password
  SF_SUBDOMAIN       account subdomain, e.g. "schumacher"  (default: schumacher)
  SF_FOLDER_PATH     target folder path (default: /Shared Folders/PARAMOUNT REPORTING)

Usage:  python sharefile_push.py file1.xlsx file2.xlsx ...
Exit code is non-zero if any file fails, so the workflow goes red.
"""
import os, sys, requests

# Use `or` so an empty env var (GitHub passes "" for a secret that doesn't exist)
# falls back to the default, not to a blank that would make an invalid URL.
SUBDOMAIN  = (os.environ.get("SF_SUBDOMAIN") or "schumacher").strip()
FOLDER_PATH = (os.environ.get("SF_FOLDER_PATH") or "/Shared Folders/PARAMOUNT REPORTING").strip()
TIMEOUT = 120


def need(name):
    v = os.environ.get(name)
    if not v:
        sys.exit(f"ERROR: required env var {name} is not set")
    return v


def authenticate():
    """Password grant -> (api_base, access_token). Uses the subdomain/apicp the
    token response returns, not guesses."""
    url = f"https://{SUBDOMAIN}.sharefile.com/oauth/token"
    data = {
        "grant_type": "password",
        "client_id": need("SF_CLIENT_ID"),
        "client_secret": need("SF_CLIENT_SECRET"),
        "username": need("SF_USERNAME"),
        "password": need("SF_PASSWORD"),
    }
    r = requests.post(url, data=data, timeout=TIMEOUT,
                      headers={"Content-Type": "application/x-www-form-urlencoded"})
    if r.status_code != 200:
        sys.exit(f"ERROR: auth failed ({r.status_code}): {r.text[:300]}")
    j = r.json()
    sub = j.get("subdomain", SUBDOMAIN)
    apicp = j.get("apicp", "sharefile.com")
    token = j["access_token"]
    api_base = f"https://{sub}.sf-api.com/sf/v3"
    print(f"auth ok: api_base={api_base}")
    return api_base, token


def auth_header(token):
    return {"Authorization": f"Bearer {token}"}


def resolve_folder_id(api_base, token):
    """Find the target folder by path -> its ShareFile Item Id."""
    r = requests.get(f"{api_base}/Items/ByPath",
                     params={"path": FOLDER_PATH},
                     headers=auth_header(token), timeout=TIMEOUT)
    if r.status_code != 200:
        sys.exit(f"ERROR: could not resolve folder '{FOLDER_PATH}' ({r.status_code}): {r.text[:300]}")
    fid = r.json().get("Id")
    if not fid:
        sys.exit(f"ERROR: folder '{FOLDER_PATH}' returned no Id: {r.text[:300]}")
    print(f"target folder: {FOLDER_PATH} -> {fid}")
    return fid


def upload_one(api_base, token, folder_id, filepath):
    """Two-step ShareFile upload: get the upload spec (ChunkUri), then POST the
    file as multipart/form-data. overwrite=true replaces (versions) same name."""
    fname = os.path.basename(filepath)
    # 1) upload spec
    r = requests.get(f"{api_base}/Items({folder_id})/Upload",
                     params={"method": "standard", "raw": "false",
                             "fileName": fname, "overwrite": "true"},
                     headers=auth_header(token), timeout=TIMEOUT)
    if r.status_code != 200:
        raise RuntimeError(f"upload spec failed for {fname} ({r.status_code}): {r.text[:300]}")
    chunk_uri = r.json().get("ChunkUri")
    if not chunk_uri:
        raise RuntimeError(f"no ChunkUri for {fname}: {r.text[:300]}")
    # 2) multipart POST (binary!)
    with open(filepath, "rb") as fh:
        files = {"File1": (fname, fh,
                 "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")}
        up = requests.post(chunk_uri, files=files, timeout=TIMEOUT)
    if up.status_code not in (200, 201):
        raise RuntimeError(f"upload POST failed for {fname} ({up.status_code}): {up.text[:300]}")
    print(f"  uploaded {fname}")


def main():
    files = sys.argv[1:]
    if not files:
        sys.exit("usage: python sharefile_push.py <file.xlsx> [more.xlsx ...]")
    missing = [f for f in files if not os.path.isfile(f)]
    if missing:
        sys.exit(f"ERROR: files not found: {missing}")
    api_base, token = authenticate()
    folder_id = resolve_folder_id(api_base, token)
    failures = []
    for f in files:
        try:
            upload_one(api_base, token, folder_id, f)
        except Exception as e:
            print(f"  FAILED {os.path.basename(f)}: {e}")
            failures.append(f)
    if failures:
        sys.exit(f"ERROR: {len(failures)} file(s) failed to upload: "
                 f"{[os.path.basename(x) for x in failures]}")
    print(f"done: {len(files)} file(s) pushed to {FOLDER_PATH}")


if __name__ == "__main__":
    main()
