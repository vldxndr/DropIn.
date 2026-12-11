from conftest import OTHER_PRIVATE_KEY, auth, make_token


def test_no_token(client):
    assert client.get("/api/v1/users/me").status_code == 401


def test_valid_token(client):
    assert client.get("/api/v1/users/me", headers=auth(make_token())).status_code == 200


def test_wrong_key(client):
    token = make_token(roles=["admin"], key=OTHER_PRIVATE_KEY)
    assert client.get("/api/v1/users/me", headers=auth(token)).status_code == 401


def test_expired_token(client):
    assert client.get("/api/v1/users/me", headers=auth(make_token(expires_in=-10))).status_code == 401


def test_wrong_issuer(client):
    token = make_token(issuer="http://evil/realms/dropin")
    assert client.get("/api/v1/users/me", headers=auth(token)).status_code == 401
