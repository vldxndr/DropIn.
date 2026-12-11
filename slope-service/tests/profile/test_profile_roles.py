from conftest import auth, make_token


def test_profile_created_from_token(client):
    token = make_token(roles=["skier"], sub="new-user", username="ana", email="ana@dropin.local")
    r = client.get("/api/v1/users/me", headers=auth(token))
    assert r.status_code == 200
    assert r.json()["username"] == "ana"
    assert r.json()["role"] == "skier"


def test_role_synced_from_keycloak(client):
    r = client.get("/api/v1/users/me", headers=auth(make_token(roles=["skier"], sub="u1")))
    assert r.json()["role"] == "skier"
    r = client.get("/api/v1/users/me", headers=auth(make_token(roles=["skier", "dispatcher"], sub="u1")))
    assert r.json()["role"] == "dispatcher"


def test_only_admin_lists_users(client, admin_headers, skier_headers):
    assert client.get("/api/v1/users", headers=admin_headers).status_code == 200
    assert client.get("/api/v1/users", headers=skier_headers).status_code == 403


def test_favorites(client, skier_headers):
    assert client.put("/api/v1/users/me/favorites/2", headers=skier_headers).status_code == 204
    assert client.get("/api/v1/users/me", headers=skier_headers).json()["favorites"] == [2]
    client.delete("/api/v1/users/me/favorites/2", headers=skier_headers)
    assert client.get("/api/v1/users/me", headers=skier_headers).json()["favorites"] == []
