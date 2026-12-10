"""Modul de autentificare: validarea token-urilor JWT emise de Keycloak."""
from conftest import OTHER_PRIVATE_KEY, auth, make_token


def test_missing_token_is_rejected(client):
    r = client.get("/api/v1/users/me")
    assert r.status_code == 401


def test_valid_token_is_accepted(client):
    r = client.get("/api/v1/users/me", headers=auth(make_token()))
    assert r.status_code == 200


def test_token_signed_with_unknown_key_is_rejected(client):
    forged = make_token(roles=["admin"], key=OTHER_PRIVATE_KEY)
    r = client.get("/api/v1/users/me", headers=auth(forged))
    assert r.status_code == 401


def test_expired_token_is_rejected(client):
    r = client.get("/api/v1/users/me", headers=auth(make_token(expires_in=-10)))
    assert r.status_code == 401
    assert "expirat" in r.json()["detail"]


def test_token_from_other_issuer_is_rejected(client):
    r = client.get("/api/v1/users/me", headers=auth(make_token(issuer="http://evil/realms/dropin")))
    assert r.status_code == 401


def test_garbage_token_is_rejected(client):
    r = client.get("/api/v1/users/me", headers=auth("not-a-jwt"))
    assert r.status_code == 401


def test_public_routes_do_not_require_token(client):
    assert client.get("/api/v1/resorts").status_code == 200
