def event(event_id, direction="in", count=1):
    return {"event_id": event_id, "turnstile_id": "T1", "direction": direction, "count": count}


def test_sensor_sends_events(client, sensor_headers):
    r = client.post("/api/v1/resorts/1/occupancy", json=event("e1", count=5), headers=sensor_headers)
    assert r.status_code == 201
    assert r.json()["current_occupancy"] == 5
    r = client.post("/api/v1/resorts/1/occupancy", json=event("e2", "out", 2), headers=sensor_headers)
    assert r.json()["current_occupancy"] == 3


def test_duplicate_counted_once(client, sensor_headers):
    client.post("/api/v1/resorts/1/occupancy", json=event("dup", count=4), headers=sensor_headers)
    r = client.post("/api/v1/resorts/1/occupancy", json=event("dup", count=4), headers=sensor_headers)
    assert r.status_code == 200
    assert r.json()["duplicate"] is True
    assert r.json()["current_occupancy"] == 4


def test_skier_cannot_send(client, skier_headers):
    r = client.post("/api/v1/resorts/1/occupancy", json=event("s1"), headers=skier_headers)
    assert r.status_code == 403
