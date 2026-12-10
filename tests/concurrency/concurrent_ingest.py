"""Test de concurenta pe stack-ul pornit (Swarm, 3 replici slope-service).

Trimite N evenimente de turnichet IN PARALEL (thread-uri), prin gateway, deci
distribuite pe toate replicile. O parte din evenimente sunt trimise de doua ori
(retry simulat). Verifica la final ca:
  1. contorul statiunii a crescut EXACT cu suma evenimentelor unice
     (nicio actualizare pierduta, niciun duplicat numarat);
  2. au raspuns mai multe replici (X-Served-By diferite).

Rulare:  python3 tests/concurrency/concurrent_ingest.py   (din radacina repo-ului)
Necesita doar Python 3 standard (fara pachete externe).
"""
import json
import os
import sys
import urllib.parse
import urllib.request
import uuid
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

BASE = os.environ.get("BASE_URL", "http://localhost")
RESORT_ID = int(os.environ.get("RESORT_ID", "3"))
N_EVENTS = int(os.environ.get("N_EVENTS", "200"))
N_DUPLICATES = int(os.environ.get("N_DUPLICATES", "50"))
WORKERS = int(os.environ.get("WORKERS", "32"))


def token(username="dispatcher1", password="dispatcher1"):
    data = urllib.parse.urlencode(
        {"grant_type": "password", "client_id": "dropin-app", "username": username, "password": password}
    ).encode()
    url = f"{BASE}/auth/realms/dropin/protocol/openid-connect/token"
    with urllib.request.urlopen(urllib.request.Request(url, data=data), timeout=10) as r:
        return json.load(r)["access_token"]


def occupancy():
    with urllib.request.urlopen(f"{BASE}/api/v1/resorts/{RESORT_ID}", timeout=10) as r:
        return json.load(r)["current_occupancy"]


def post(tok, event):
    req = urllib.request.Request(
        f"{BASE}/api/v1/resorts/{RESORT_ID}/occupancy",
        data=json.dumps(event).encode(),
        headers={"Content-Type": "application/json", "Authorization": f"Bearer {tok}"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.status, r.headers.get("X-Served-By")


def main():
    print("ATENTIE: opriti simulatorul inainte (scaleaza la 0), altfel modifica si el contorul:")
    print("  docker service scale dropin_turnstile-simulator=0\n")
    tok = token()
    before = occupancy()
    events = [
        {"event_id": f"conc-{uuid.uuid4()}", "turnstile_id": "TEST", "direction": "in", "count": 1}
        for _ in range(N_EVENTS)
    ]
    payloads = events + events[:N_DUPLICATES]  # retry-uri: aceleasi event_id

    with ThreadPoolExecutor(max_workers=WORKERS) as pool:
        results = list(pool.map(lambda e: post(tok, e), payloads))

    after = occupancy()
    statuses = Counter(s for s, _ in results)
    replicas = Counter(r for _, r in results)
    expected = before + N_EVENTS

    print(f"Trimise: {len(payloads)} request-uri ({N_EVENTS} unice + {N_DUPLICATES} duplicate), {WORKERS} thread-uri")
    print(f"Coduri HTTP: {dict(statuses)}   (201 = nou, 200 = duplicat ignorat)")
    print(f"Replici care au raspuns: {dict(replicas)}")
    print(f"Ocupare: inainte={before}, dupa={after}, asteptat={expected}")

    ok = after == expected and statuses.get(201) == N_EVENTS and statuses.get(200) == N_DUPLICATES
    print("\nREZULTAT:", "OK - nicio actualizare pierduta, niciun duplicat numarat" if ok else "ESEC")
    if len(replicas) < 2:
        print("Avertisment: a raspuns o singura replica (verificati 'docker service ls').")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
