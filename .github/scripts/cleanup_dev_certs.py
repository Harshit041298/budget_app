"""Revokes the throwaway "Apple Development" certificates that cloud signing creates on every CI run.

Without a Mac, each signed archive makes Xcode create a new development certificate through the
App Store Connect API key (named "... Created via API ..."). They pile up until Apple's limit is hit.
Only those API-created DEVELOPMENT certificates are revoked; distribution certificates (which sign
TestFlight builds) are never touched. Prints names only, no secrets. Never fails the build.
"""
import json
import os
import sys
import time
import urllib.error
import urllib.request

import jwt  # pyjwt

API = "https://api.appstoreconnect.apple.com/v1"
DEV_TYPES = {"DEVELOPMENT", "IOS_DEVELOPMENT"}


def token():
    with open(os.path.expanduser(os.environ["ASC_KEY_PATH"])) as f:
        key = f.read()
    now = int(time.time())
    return jwt.encode(
        {"iss": os.environ["ASC_ISSUER_ID"], "iat": now, "exp": now + 1200, "aud": "appstoreconnect-v1"},
        key, algorithm="ES256", headers={"kid": os.environ["ASC_KEY_ID"], "typ": "JWT"},
    )


def call(method, url):
    req = urllib.request.Request(url if url.startswith("http") else API + url, method=method)
    req.add_header("Authorization", "Bearer " + token())
    try:
        with urllib.request.urlopen(req) as resp:
            body = resp.read()
            return json.loads(body) if body else {}
    except urllib.error.HTTPError as e:
        print(f"App Store Connect API {method} failed: HTTP {e.code}: {e.read().decode()[:300]}")
        return None


certs = []
url = "/certificates?limit=200"
while url:
    page = call("GET", url)
    if page is None:
        sys.exit(0)
    certs += page.get("data", [])
    url = page.get("links", {}).get("next")

def label(c):
    a = c["attributes"]
    return (a.get("name") or "") + " " + (a.get("displayName") or "")

targets = [c for c in certs
           if c["attributes"].get("certificateType") in DEV_TYPES and "created via api" in label(c).lower()]
print(f"{len(certs)} certificate(s); revoking {len(targets)} CI-created development certificate(s).")
for c in targets:
    if call("DELETE", f"/certificates/{c['id']}") is not None:
        print(f"Revoked: {label(c).strip()} (expires {str(c['attributes'].get('expirationDate', '?'))[:10]})")
