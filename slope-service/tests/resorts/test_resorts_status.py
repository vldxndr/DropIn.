"""Statiuni, meteo si actualizarea starii partiilor/instalatiilor (baza de date + autorizare)."""


def test_list_resorts_returns_demo_data(client):
    r = client.get("/api/v1/resorts")
    assert r.status_code == 200
    names = [x["name"] for x in r.json()]
    assert "Sinaia" in names and "Poiana Brasov" in names
    sinaia = r.json()[0]
    assert sinaia["total_slopes"] == 4 and sinaia["open_slopes"] == 3


def test_resort_detail_and_404(client):
    r = client.get("/api/v1/resorts/1")
    assert r.status_code == 200
    assert len(r.json()["slopes"]) == 4
    assert client.get("/api/v1/resorts/999").status_code == 404


def test_get_weather(client):
    r = client.get("/api/v1/resorts/1/weather")
    assert r.status_code == 200
    assert r.json()["current"]["snow_depth_cm"] == 85


def test_dispatcher_adds_weather_and_it_becomes_current(client, dispatcher_headers):
    body = {"temperature_c": -10.5, "snow_depth_cm": 120, "wind_kmh": 40, "conditions": "viscol"}
    r = client.post("/api/v1/resorts/1/weather", json=body, headers=dispatcher_headers)
    assert r.status_code == 201
    assert r.json()["validated_by"] is not None
    current = client.get("/api/v1/resorts/1/weather").json()["current"]
    assert current["snow_depth_cm"] == 120


def test_skier_cannot_add_weather(client, skier_headers):
    body = {"temperature_c": 0, "snow_depth_cm": 10, "wind_kmh": 0, "conditions": "senin"}
    assert client.post("/api/v1/resorts/1/weather", json=body, headers=skier_headers).status_code == 403


def test_invalid_weather_is_rejected(client, dispatcher_headers):
    body = {"temperature_c": -200, "snow_depth_cm": -5, "wind_kmh": 0, "conditions": "x"}
    assert client.post("/api/v1/resorts/1/weather", json=body, headers=dispatcher_headers).status_code == 422


def test_status_requires_dispatcher(client, skier_headers):
    body = {"slopes": [{"id": 1, "is_open": False, "expected_version": 1}]}
    assert client.post("/api/v1/resorts/1/status", json=body).status_code == 401
    assert client.post("/api/v1/resorts/1/status", json=body, headers=skier_headers).status_code == 403


def test_dispatcher_updates_status_and_version_increments(client, dispatcher_headers):
    body = {
        "slopes": [{"id": 1, "is_open": False, "expected_version": 1}],
        "lifts": [{"id": 3, "status": "operational", "expected_version": 1}],
    }
    r = client.post("/api/v1/resorts/1/status", json=body, headers=dispatcher_headers)
    assert r.status_code == 200
    slope = next(s for s in r.json()["slopes"] if s["id"] == 1)
    lift = next(l for l in r.json()["lifts"] if l["id"] == 3)
    assert slope["is_open"] is False and slope["version"] == 2
    assert lift["status"] == "operational" and lift["version"] == 2


def test_stale_version_returns_409_and_nothing_is_applied(client, dispatcher_headers):
    # Dispecerul A modifica partia 1 (versiune 1 -> 2)
    client.post("/api/v1/resorts/1/status", json={"slopes": [{"id": 1, "is_open": False, "expected_version": 1}]},
                headers=dispatcher_headers)
    # Dispecerul B inca are versiunea 1 si trimite o modificare pe 2 partii
    body = {"slopes": [{"id": 2, "is_open": False, "expected_version": 1},
                       {"id": 1, "is_open": True, "expected_version": 1}]}
    r = client.post("/api/v1/resorts/1/status", json=body, headers=dispatcher_headers)
    assert r.status_code == 409
    # Totul sau nimic: nici partia 2 nu a fost modificata
    slopes = {s["id"]: s for s in client.get("/api/v1/resorts/1").json()["slopes"]}
    assert slopes[1]["is_open"] is False
    assert slopes[2]["is_open"] is True and slopes[2]["version"] == 1


def test_cannot_update_slope_of_another_resort(client, dispatcher_headers):
    body = {"slopes": [{"id": 5, "is_open": False, "expected_version": 1}]}  # partia 5 e in Poiana Brasov
    assert client.post("/api/v1/resorts/1/status", json=body, headers=dispatcher_headers).status_code == 404


def test_empty_status_update_is_rejected(client, dispatcher_headers):
    assert client.post("/api/v1/resorts/1/status", json={}, headers=dispatcher_headers).status_code == 422
