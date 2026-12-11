import os
import time
import uuid

os.environ["DATABASE_URL"] = "sqlite:////tmp/dropin-test.db"
os.environ["KEYCLOAK_ISSUER"] = "http://test/auth/realms/dropin"

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi.testclient import TestClient

from app.auth import TokenVerifier, get_token_verifier
from app.db import Base, engine
from app.main import app
from app.seed import seed_demo_data

ISSUER = os.environ["KEYCLOAK_ISSUER"]
PRIVATE_KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)
OTHER_PRIVATE_KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)


# in tests we sign the tokens ourselves instead of asking keycloak
class KeycloakStub(TokenVerifier):
    def __init__(self):
        self.issuer = ISSUER

    def signing_key(self, token):
        return PRIVATE_KEY.public_key()


@pytest.fixture()
def client():
    Base.metadata.drop_all(engine)
    with engine.begin() as conn:
        Base.metadata.create_all(conn)
        seed_demo_data(conn)
    app.dependency_overrides[get_token_verifier] = KeycloakStub
    # no "with" so the startup code (wait for postgres) doesn't run
    return TestClient(app)


def make_token(roles=("skier",), sub=None, username="skier1", email=None, issuer=ISSUER, expires_in=300,
               key=PRIVATE_KEY):
    now = int(time.time())
    claims = {
        "sub": sub or str(uuid.uuid4()),
        "iss": issuer,
        "iat": now,
        "exp": now + expires_in,
        "preferred_username": username,
        "email": email,
        "realm_access": {"roles": list(roles)},
    }
    return jwt.encode(claims, key, algorithm="RS256")


def auth(token):
    return {"Authorization": "Bearer " + token}


@pytest.fixture()
def skier_headers():
    return auth(make_token(["skier"], "skier-sub", "skier1"))


@pytest.fixture()
def dispatcher_headers():
    return auth(make_token(["skier", "dispatcher"], "disp-sub", "dispatcher1"))


@pytest.fixture()
def admin_headers():
    return auth(make_token(["admin"], "admin-sub", "admin1"))


@pytest.fixture()
def sensor_headers():
    return auth(make_token(["sensor"], "sensor-sub", "sensor"))
