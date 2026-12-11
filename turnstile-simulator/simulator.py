import json
import os
import random
import socket
import time
import urllib.parse
import urllib.request
import uuid

API_URL = os.environ["API_URL"]
TOKEN_URL = os.environ["TOKEN_URL"]
CLIENT_ID = os.environ.get("CLIENT_ID", "turnstile-sensor")
INTERVAL = float(os.environ.get("INTERVAL_SECONDS", "3"))
RESORTS = [1, 2, 3, 4]
NAME = socket.gethostname()

with open(os.environ["CLIENT_SECRET_FILE"]) as f:
    SECRET = f.read().strip()


def get_token():
    data = urllib.parse.urlencode({"grant_type": "client_credentials", "client_id": CLIENT_ID,
                                   "client_secret": SECRET}).encode()
    with urllib.request.urlopen(TOKEN_URL, data=data) as r:
        return json.load(r)["access_token"]


def send(token, resort, event):
    req = urllib.request.Request(API_URL + f"/resorts/{resort}/occupancy", data=json.dumps(event).encode(),
                                 headers={"Content-Type": "application/json", "Authorization": "Bearer " + token})
    with urllib.request.urlopen(req) as r:
        return json.load(r), r.headers.get("X-Served-By")


last = None
while True:
    try:
        token = get_token()
        # sometimes send the last event again, like a sensor that retries after a timeout
        if last and random.random() < 0.1:
            resort, event = last
        else:
            resort = random.choice(RESORTS)
            event = {"event_id": str(uuid.uuid4()), "turnstile_id": NAME,
                     "direction": random.choice(["in", "in", "out"]), "count": random.randint(1, 5)}
            last = (resort, event)
        result, replica = send(token, resort, event)
        print(f"resort {resort} {event['direction']} {event['count']} -> {result['current_occupancy']}"
              f" duplicate={result['duplicate']} replica={replica}", flush=True)
    except Exception as e:
        print("error:", e, flush=True)
        time.sleep(5)
    time.sleep(INTERVAL)
