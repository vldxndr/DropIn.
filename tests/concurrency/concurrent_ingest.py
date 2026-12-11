import json
import urllib.parse
import urllib.request
import uuid
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

BASE = "http://localhost"
RESORT = 3
EVENTS = 200
DUPLICATES = 50


def get_token():
    data = urllib.parse.urlencode({"grant_type": "password", "client_id": "dropin-app",
                                   "username": "dispatcher1", "password": "dispatcher1"}).encode()
    with urllib.request.urlopen(BASE + "/auth/realms/dropin/protocol/openid-connect/token", data=data) as r:
        return json.load(r)["access_token"]


def occupancy():
    with urllib.request.urlopen(f"{BASE}/api/v1/resorts/{RESORT}") as r:
        return json.load(r)["current_occupancy"]


def post(event):
    req = urllib.request.Request(f"{BASE}/api/v1/resorts/{RESORT}/occupancy", data=json.dumps(event).encode(),
                                 headers={"Content-Type": "application/json", "Authorization": "Bearer " + token})
    with urllib.request.urlopen(req) as r:
        return r.status, r.headers.get("X-Served-By")


# stop the simulator first: docker service scale dropin_turnstile-simulator=0
token = get_token()
before = occupancy()
events = [{"event_id": str(uuid.uuid4()), "turnstile_id": "test", "direction": "in", "count": 1}
          for _ in range(EVENTS)]

with ThreadPoolExecutor(32) as pool:
    results = list(pool.map(post, events + events[:DUPLICATES]))

after = occupancy()
print("status codes:", Counter(s for s, _ in results))
print("replicas:", Counter(r for _, r in results))
print(f"before {before}, after {after}, expected {before + EVENTS}")
print("OK" if after == before + EVENTS else "FAIL")
