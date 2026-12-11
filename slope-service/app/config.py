import os


def read_secret(path):
    with open(path) as f:
        return f.read().strip()


if os.getenv("DATABASE_URL"):
    DATABASE_URL = os.environ["DATABASE_URL"]
else:
    DATABASE_URL = "postgresql+psycopg2://{}:{}@{}:{}/{}".format(
        os.environ["DB_USER"], read_secret(os.environ["DB_PASSWORD_FILE"]),
        os.environ["DB_HOST"], os.environ["DB_PORT"], os.environ["DB_NAME"])

KEYCLOAK_URL = os.getenv("KEYCLOAK_INTERNAL_URL", "http://keycloak:8080/auth")
KEYCLOAK_REALM = os.getenv("KEYCLOAK_REALM", "dropin")
KEYCLOAK_ISSUER = os.environ["KEYCLOAK_ISSUER"]
JWKS_URL = f"{KEYCLOAK_URL}/realms/{KEYCLOAK_REALM}/protocol/openid-connect/certs"
