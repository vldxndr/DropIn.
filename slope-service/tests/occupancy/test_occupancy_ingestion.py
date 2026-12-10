"""Ingestia evenimentelor de la turnicheti: idempotenta + contor consistent."""


def _event(event_id, direction="in", count=1, turnstile="T1"):
    return {"event_id": event_id, "turnstile_id": turnstile, "direction": direction, "count": count}


def test_sensor_can_ingest_and_counter_updates(client, sensor_headers):
    r = client.post("/api/v1/resorts/1/occupancy", json=_event("e1", count=5), headers=sensor_headers)
    assert r.status_code == 201
    assert r.json() == {"resort_id": 1, "event_id": "e1", "duplicate": False, "current_occupancy": 5}
    r = client.post("/api/v1/resorts/1/occupancy", json=_event("e2", "out", 2), headers=sensor_headers)
    assert r.json()["current_occupancy"] == 3
    assert client.get("/api/v1/resorts/1").json()["current_occupancy"] == 3


def test_duplicate_event_is_counted_once(client, sensor_headers):
    client.post("/api/v1/resorts/1/occupancy", json=_event("dup", count=4), headers=sensor_headers)
    r = client.post("/api/v1/resorts/1/occupancy", json=_event("dup", count=4), headers=sensor_headers)
    assert r.status_code == 200
    assert r.json()["duplicate"] is True
    assert r.json()["current_occupancy"] == 4


def test_occupancy_never_goes_below_zero(client, sensor_headers):
    r = client.post("/api/v1/resorts/2/occupancy", json=_event("o1", "out", 10), headers=sensor_headers)
    assert r.json()["current_occupancy"] == 0


def test_dispatcher_can_also_ingest(client, dispatcher_headers):
    r = client.post("/api/v1/resorts/1/occupancy", json=_event("d1"), headers=dispatcher_headers)
    assert r.status_code == 201


def test_skier_cannot_ingest(client, skier_headers):
    assert client.post("/api/v1/resorts/1/occupancy", json=_event("s1"), headers=skier_headers).status_code == 403


def test_unauthenticated_cannot_ingest(client):
    assert client.post("/api/v1/resorts/1/occupancy", json=_event("u1")).status_code == 401


def test_invalid_payload_is_rejected(client, sensor_headers):
    bad = {"event_id": "", "turnstile_id": "T1", "direction": "sideways", "count": 0}
    assert client.post("/api/v1/resorts/1/occupancy", json=bad, headers=sensor_headers).status_code == 422


def test_unknown_resort_returns_404(client, sensor_headers):
    assert client.post("/api/v1/resorts/999/occupancy", json=_event("x"), headers=sensor_headers).status_code == 404
