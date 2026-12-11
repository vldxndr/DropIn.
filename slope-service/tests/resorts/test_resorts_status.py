def test_list_resorts(client):
    r = client.get("/api/v1/resorts")
    assert r.status_code == 200
    assert r.json()[0]["name"] == "Sinaia"


def test_resort_not_found(client):
    assert client.get("/api/v1/resorts/999").status_code == 404


def test_add_weather(client, dispatcher_headers, skier_headers):
    body = {"temperature_c": -10, "snow_depth_cm": 120, "wind_kmh": 40, "conditions": "blizzard"}
    assert client.post("/api/v1/resorts/1/weather", json=body, headers=skier_headers).status_code == 403
    assert client.post("/api/v1/resorts/1/weather", json=body, headers=dispatcher_headers).status_code == 201
    assert client.get("/api/v1/resorts/1/weather").json()[0]["snow_depth_cm"] == 120


def test_update_status(client, dispatcher_headers):
    body = {"slopes": [{"id": 1, "is_open": False, "expected_version": 1}]}
    r = client.post("/api/v1/resorts/1/status", json=body, headers=dispatcher_headers)
    assert r.status_code == 200
    assert r.json()["slopes"][0]["version"] == 2


def test_old_version_gives_409(client, dispatcher_headers):
    body = {"slopes": [{"id": 1, "is_open": False, "expected_version": 1}]}
    client.post("/api/v1/resorts/1/status", json=body, headers=dispatcher_headers)
    # same request again, the version is 2 now
    r = client.post("/api/v1/resorts/1/status", json=body, headers=dispatcher_headers)
    assert r.status_code == 409
