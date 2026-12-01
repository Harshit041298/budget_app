"""Makes sure the Apple developer account has at least one enabled iOS device.

Xcode's automatic signing needs a development profile to archive, and Apple only creates
one when a device is registered. If none is, this registers a placeholder named
"CI placeholder" (uses one device slot; it can be disabled on developer.apple.com).
Uses the App Store Connect API key from the environment. Prints no secrets.
"""
import json
import os
import sys
import time
import urllib.error
import urllib.request

import jwt  # pyjwt

API = "https://api.appstoreconnect.apple.com/v1"
PLACEHOLDER_UDID = "00008101-000A11B22C33D44E"


def token():
    with open(os.path.expanduser(os.environ["ASC_KEY_PATH"])) as f:
        key = f.read()
    now = int(time.time())
    return jwt.encode(
        {"iss": os.environ["ASC_ISSUER_ID"], "iat": now, "exp": now + 1200, "aud": "appstoreconnect-v1"},
        key, algorithm="ES256", headers={"kid": os.environ["ASC_KEY_ID"], "typ": "JWT"},
    )


def call(method, path, body=None):
    req = urllib.request.Request(API + path, method=method,
                                 data=json.dumps(body).encode() if body else None)
    req.add_header("Authorization", "Bearer " + token())
    req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req) as resp:
            return json.load(resp)
    except urllib.error.HTTPError as e:
        print(f"App Store Connect API {method} {path} failed: HTTP {e.code}: {e.read().decode()[:500]}")
        sys.exit(1)


devices = call("GET", "/devices?filter[platform]=IOS&filter[status]=ENABLED&limit=5")["data"]
if devices:
    print(f"{len(devices)} enabled iOS device(s) already registered; nothing to do.")
else:
    call("POST", "/devices", {"data": {"type": "devices", "attributes": {
        "name": "CI placeholder", "udid": PLACEHOLDER_UDID, "platform": "IOS"}}})
    print("Registered placeholder device 'CI placeholder'.")
