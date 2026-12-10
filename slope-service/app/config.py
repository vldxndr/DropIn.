"""Configuratia serviciului, citita EXCLUSIV din variabile de mediu.

Regula 8 din enunt: adresele celorlalte servicii (DNS-uri Docker) nu se
hardcodeaza in cod, ci vin din environment (setate in docker-stack.yml).
"""
import os
from functools import lru_cache


def _read_secret(name: str, default: str = "") -> str:
    """Citeste o valoare fie din <NAME>_FILE (Docker secret), fie din <NAME>."""
    file_path = os.getenv(f"{name}_FILE")
    if file_path and os.path.exists(file_path):
        with open(file_path, encoding="utf-8") as f:
            return f.read().strip()
    return os.getenv(name, default)


class Settings:
    def __init__(self) -> None:
        # --- Baza de date ---
        # DATABASE_URL are prioritate (folosit la teste, ex. sqlite).
        explicit_url = os.getenv("DATABASE_URL")
        if explicit_url:
            self.database_url = explicit_url
        else:
            host = os.environ.get("DB_HOST", "localhost")
            port = os.environ.get("DB_PORT", "5432")
            name = os.environ.get("DB_NAME", "dropin")
            user = os.environ.get("DB_USER", "dropin")
            password = _read_secret("DB_PASSWORD")
            self.database_url = f"postgresql+psycopg2://{user}:{password}@{host}:{port}/{name}"

        # --- Keycloak ---
        # URL intern (DNS Docker), folosit pentru a descarca cheile publice (JWKS).
        self.keycloak_internal_url = os.environ.get("KEYCLOAK_INTERNAL_URL", "http://localhost:8080/auth")
        self.keycloak_realm = os.environ.get("KEYCLOAK_REALM", "dropin")
        # Issuer-ul asteptat in token (URL-ul public al Keycloak, vazut de clienti).
        self.keycloak_issuer = os.environ.get(
            "KEYCLOAK_ISSUER", f"{self.keycloak_internal_url}/realms/{self.keycloak_realm}"
        )

        self.seed_demo_data = os.getenv("SEED_DEMO_DATA", "true").lower() == "true"

    @property
    def jwks_url(self) -> str:
        return f"{self.keycloak_internal_url}/realms/{self.keycloak_realm}/protocol/openid-connect/certs"


@lru_cache
def get_settings() -> Settings:
    return Settings()
