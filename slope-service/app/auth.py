"""Modulul de autentificare + management al rolurilor.

Flux:
  1. Clientul obtine un access token (JWT) de la Keycloak (OAuth2 / OpenID Connect).
  2. Il trimite la API in header-ul  Authorization: Bearer <token>.
  3. Verificam semnatura RS256 cu cheia publica a realm-ului (JWKS), expirarea
     si issuer-ul. Nu avem nevoie de parola utilizatorului - doar de cheia publica.
  4. Din claim-urile token-ului (sub, preferred_username, email, realm_access.roles)
     cream AUTOMAT profilul local al utilizatorului (sau il actualizam).
"""
import logging
from dataclasses import dataclass, field
from datetime import datetime, timezone
from functools import lru_cache
from typing import List, Optional

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .config import get_settings
from .db import get_db
from .models import Role, User

log = logging.getLogger(__name__)

bearer_scheme = HTTPBearer(auto_error=False)

# Ordinea conteaza: rolul "cel mai puternic" devine rolul profilului local.
ROLE_PRIORITY = [Role.ADMIN, Role.DISPATCHER, Role.SKIER]
APP_ROLE_NAMES = {r.value for r in ROLE_PRIORITY}
# Rol tehnic pentru senzorii de turnicheti (client_credentials, fara profil de user).
SENSOR_ROLE = "sensor"


@dataclass
class TokenData:
    sub: str
    username: str
    email: Optional[str]
    full_name: Optional[str]
    roles: List[str] = field(default_factory=list)

    @property
    def app_role(self) -> Role:
        for role in ROLE_PRIORITY:
            if role.value in self.roles:
                return role
        return Role.SKIER


class TokenVerifier:
    """Verifica JWT-urile emise de Keycloak folosind cheile publice (JWKS)."""

    def __init__(self, jwks_url: str, issuer: str) -> None:
        self.issuer = issuer
        # PyJWKClient descarca si cache-uieste cheile; le re-descarca daca apare un "kid" nou
        # (ex. dupa rotirea cheilor in Keycloak).
        self._jwks_client = jwt.PyJWKClient(jwks_url, cache_keys=True, lifespan=300)

    def signing_key(self, token: str):
        return self._jwks_client.get_signing_key_from_jwt(token).key

    def verify(self, token: str) -> TokenData:
        try:
            key = self.signing_key(token)
            claims = jwt.decode(
                token,
                key,
                algorithms=["RS256"],
                issuer=self.issuer,
                # Keycloak pune implicit aud="account"; validam issuer + semnatura + expirarea.
                options={"verify_aud": False, "require": ["exp", "iat", "sub"]},
            )
        except jwt.ExpiredSignatureError:
            raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Token expirat")
        except jwt.PyJWKClientError as exc:
            log.warning("Nu pot obtine cheia publica: %s", exc)
            raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Token invalid (cheie necunoscuta)")
        except jwt.InvalidTokenError as exc:
            raise HTTPException(status.HTTP_401_UNAUTHORIZED, f"Token invalid: {exc}")

        roles = claims.get("realm_access", {}).get("roles", [])
        return TokenData(
            sub=claims["sub"],
            username=claims.get("preferred_username") or claims["sub"],
            email=claims.get("email"),
            full_name=claims.get("name"),
            roles=list(roles),
        )


@lru_cache
def get_token_verifier() -> TokenVerifier:
    settings = get_settings()
    return TokenVerifier(settings.jwks_url, settings.keycloak_issuer)


def get_token_data(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    verifier: TokenVerifier = Depends(get_token_verifier),
) -> TokenData:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED,
            "Lipseste header-ul Authorization: Bearer <token>",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return verifier.verify(credentials.credentials)


def provision_user(db: Session, token: TokenData) -> User:
    """Creeaza sau actualizeaza profilul local pe baza meta-datelor din token.

    Caz de concurenta: la primul login, clientul poate trimite mai multe request-uri
    in paralel, care ajung pe replici DIFERITE. Ambele vad "userul nu exista" si
    incearca INSERT. Constrangerea UNIQUE pe keycloak_id face ca doar unul sa
    reuseasca; celalalt prinde IntegrityError, face rollback si citeste randul existent.
    """
    user = db.scalar(select(User).where(User.keycloak_id == token.sub))
    if user is None:
        user = User(
            keycloak_id=token.sub,
            username=token.username,
            email=token.email,
            full_name=token.full_name,
            role=token.app_role,
        )
        db.add(user)
        try:
            db.commit()
            log.info("Profil nou creat automat pentru %s (rol %s)", token.username, token.app_role.value)
            return user
        except IntegrityError:
            db.rollback()
            user = db.scalar(select(User).where(User.keycloak_id == token.sub))
            if user is None:  # nu ar trebui sa se intample
                raise

    # Sincronizam meta-datele: rolurile se gestioneaza in Keycloak, aplicatia doar le reflecta.
    user.username = token.username
    user.email = token.email
    user.full_name = token.full_name
    user.role = token.app_role
    user.last_login_at = datetime.now(timezone.utc)
    db.commit()
    return user


def get_current_user(token: TokenData = Depends(get_token_data), db: Session = Depends(get_db)) -> User:
    has_app_role = bool(set(token.roles) & APP_ROLE_NAMES)
    if SENSOR_ROLE in token.roles and not has_app_role:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Conturile de senzor nu au profil de utilizator")
    return provision_user(db, token)


def require_roles(*allowed: Role):
    """Dependency factory: permite accesul doar utilizatorilor cu unul din rolurile date."""

    def checker(user: User = Depends(get_current_user)) -> User:
        if user.role not in allowed:
            raise HTTPException(
                status.HTTP_403_FORBIDDEN,
                f"Acces interzis: este necesar unul din rolurile {[r.value for r in allowed]}",
            )
        return user

    return checker


def require_sensor_or_roles(*allowed: Role):
    """Pentru ingestia de la turnicheti: accepta rolul tehnic 'sensor' SAU rolurile date."""

    def checker(token: TokenData = Depends(get_token_data), db: Session = Depends(get_db)) -> TokenData:
        if SENSOR_ROLE in token.roles:
            return token
        if token.app_role in allowed:
            provision_user(db, token)
            return token
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Acces permis doar senzorilor sau dispecerilor")

    return checker
