"""Simulator de turnicheti (componenta proprie #2).

Fiecare replica a acestui serviciu se comporta ca un set de turnicheti dintr-o
statiune: obtine un token OAuth2 prin "client_credentials" de la Keycloak
(cont de serviciu cu rolul "sensor") si trimite periodic evenimente de intrare/
iesire catre API, prin gateway.

Ca sa demonstram idempotenta, din cand in cand RETRIMITE un eveniment deja
trimis (ca un senzor care nu a primit raspuns si face retry). API-ul trebuie
sa-l ignore, chiar daca retry-ul ajunge pe alta replica a slope-service.
"""
import json
import logging
import os
import random
import socket
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("turnstile")

API_URL = os.environ["API_URL"]            # ex. http://gateway/api/v1
TOKEN_URL = os.environ["TOKEN_URL"]        # ex. http://gateway/auth/realms/dropin/protocol/openid-connect/token
CLIENT_ID = os.environ.get("CLIENT_ID", "turnstile-sensor")
INTERVAL = float(os.environ.get("INTERVAL_SECONDS", "3"))
DUPLICATE_RATE = float(os.environ.get("DUPLICATE_RATE", "0.1"))
RESORT_IDS = [int(x) for x in os.environ.get("RESORT_IDS", "1,2,3,4").split(",")]
NODE = socket.gethostname()


def read_secret() -> str:
    path = os.environ.get("CLIENT_SECRET_FILE")
    if path:
        with open(path, encoding="utf-8") as f:
            return f.read().strip()
    return os.environ["CLIENT_SECRET"]


class TokenProvider:
    def __init__(self) -> None:
        self.secret = read_secret()
        self.token = None
        self.expires_at = 0.0

    def get(self) -> str:
        if self.token and time.time() < self.expires_at - 30:
            return self.token
        data = urllib.parse.urlencode(
            {"grant_type": "client_credentials", "client_id": CLIENT_ID, "client_secret": self.secret}
        ).encode()
        with urllib.request.urlopen(urllib.request.Request(TOKEN_URL, data=data), timeout=10) as resp:
            body = json.load(resp)
        self.token = body["access_token"]
        self.expires_at = time.time() + body.get("expires_in", 60)
        log.info("Token nou obtinut de la Keycloak (expira in %ss)", body.get("expires_in"))
        return self.token


def send(tokens: TokenProvider, resort_id: int, event: dict) -> dict:
    req = urllib.request.Request(
        f"{API_URL}/resorts/{resort_id}/occupancy",
        data=json.dumps(event).encode(),
        headers={"Content-Type": "application/json", "Authorization": f"Bearer {tokens.get()}"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=10) as resp:
        result = json.load(resp)
        result["_served_by"] = resp.headers.get("X-Served-By")
        return result


def main() -> None:
    tokens = TokenProvider()
    sent = []  # ultimele evenimente, pentru retry-uri simulate
    log.info("Simulator %s pornit: statiuni %s, interval %ss", NODE, RESORT_IDS, INTERVAL)
    while True:
        try:
            if sent and random.random() < DUPLICATE_RATE:
                resort_id, event = random.choice(sent)
                kind = "RETRY"
            else:
                resort_id = random.choice(RESORT_IDS)
                # dimineata intra mai multi decat ies
                direction = "in" if random.random() < 0.65 else "out"
                event = {
                    "event_id": f"{NODE}-{uuid.uuid4()}",
                    "turnstile_id": f"T{random.randint(1, 6)}-{NODE[:6]}",
                    "direction": direction,
                    "count": random.randint(1, 8),
                }
                sent = (sent + [(resort_id, event)])[-50:]
                kind = "EVENT"
            result = send(tokens, resort_id, event)
            log.info(
                "%s resort=%s %s x%s -> occupancy=%s duplicate=%s (replica %s)",
                kind, resort_id, event["direction"], event["count"],
                result["current_occupancy"], result["duplicate"], result["_served_by"],
            )
        except urllib.error.HTTPError as exc:
            log.warning("HTTP %s: %s", exc.code, exc.read()[:200])
            if exc.code == 401:
                tokens.token = None
        except Exception as exc:  # noqa: BLE001 - serviciile pot fi inca in pornire
            log.warning("Eroare (reincerc): %s", exc)
            time.sleep(5)
        time.sleep(INTERVAL)


if __name__ == "__main__":
    main()
