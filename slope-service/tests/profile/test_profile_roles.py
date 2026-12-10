"""Modul de profil utilizator: creare automata din token + managementul rolurilor."""
from conftest import auth, make_token


def test_profile_is_created_automatically_from_token(client):
    token = make_token(roles=["skier"], sub="new-user", username="ana", email="ana@dropin.local")
    r = client.get("/api/v1/users/me", headers=auth(token))
    assert r.status_code == 200
    body = r.json()
    assert body["keycloak_id"] == "new-user"
    assert body["username"] == "ana"
    assert body["email"] == "ana@dropin.local"
    assert body["role"] == "skier"


def test_same_user_is_not_duplicated(client):
    token = make_token(sub="same-user")
    first = client.get("/api/v1/users/me", headers=auth(token)).json()
    second = client.get("/api/v1/users/me", headers=auth(token)).json()
    assert first["id"] == second["id"]


def test_role_changes_in_keycloak_are_synced(client):
    sub = "promoted-user"
    r = client.get("/api/v1/users/me", headers=auth(make_token(roles=["skier"], sub=sub)))
    assert r.json()["role"] == "skier"
    r = client.get("/api/v1/users/me", headers=auth(make_token(roles=["skier", "dispatcher"], sub=sub)))
    assert r.json()["role"] == "dispatcher"


def test_highest_role_wins(client):
    r = client.get("/api/v1/users/me", headers=auth(make_token(roles=["skier", "dispatcher", "admin"])))
    assert r.json()["role"] == "admin"


def test_admin_can_list_users(client, admin_headers, skier_headers):
    client.get("/api/v1/users/me", headers=skier_headers)
    r = client.get("/api/v1/users", headers=admin_headers)
    assert r.status_code == 200
    usernames = {u["username"] for u in r.json()}
    assert {"skier1", "admin1"} <= usernames


def test_skier_cannot_list_users(client, skier_headers):
    assert client.get("/api/v1/users", headers=skier_headers).status_code == 403


def test_dispatcher_cannot_list_users(client, dispatcher_headers):
    assert client.get("/api/v1/users", headers=dispatcher_headers).status_code == 403


def test_sensor_account_has_no_user_profile(client, sensor_headers):
    assert client.get("/api/v1/users/me", headers=sensor_headers).status_code == 403


def test_favorites_add_is_idempotent_and_remove_works(client, skier_headers):
    assert client.put("/api/v1/users/me/favorites/1", headers=skier_headers).status_code == 204
    assert client.put("/api/v1/users/me/favorites/1", headers=skier_headers).status_code == 204
    assert client.put("/api/v1/users/me/favorites/2", headers=skier_headers).status_code == 204
    assert client.get("/api/v1/users/me", headers=skier_headers).json()["favorite_resort_ids"] == [1, 2]

    assert client.delete("/api/v1/users/me/favorites/1", headers=skier_headers).status_code == 204
    assert client.get("/api/v1/users/me", headers=skier_headers).json()["favorite_resort_ids"] == [2]


def test_favorite_unknown_resort_returns_404(client, skier_headers):
    assert client.put("/api/v1/users/me/favorites/999", headers=skier_headers).status_code == 404
