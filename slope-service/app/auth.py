from datetime import datetime, timezone
from functools import lru_cache

import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .config import get_settings
from .db import get_db
from .models import Role, User

bearer = HTTPBearer(auto_error=False)


def best_role(roles):
    if "admin" in roles:
        return Role.ADMIN
    if "dispatcher" in roles:
        return Role.DISPATCHER
    return Role.SKIER


class TokenVerifier:
    def __init__(self, jwks_url, issuer):
        self.issuer = issuer
        self.jwks = jwt.PyJWKClient(jwks_url)

    def signing_key(self, token):
        return self.jwks.get_signing_key_from_jwt(token).key

    def verify(self, token):
        try:
            # keycloak puts aud=account in every token so we don't check aud
            return jwt.decode(token, self.signing_key(token), algorithms=["RS256"], issuer=self.issuer,
                              options={"verify_aud": False})
        except jwt.ExpiredSignatureError:
            raise HTTPException(401, "token expired")
        except (jwt.InvalidTokenError, jwt.PyJWKClientError):
            raise HTTPException(401, "invalid token")


@lru_cache
def get_token_verifier():
    s = get_settings()
    return TokenVerifier(s.jwks_url, s.keycloak_issuer)


def get_claims(creds: HTTPAuthorizationCredentials = Depends(bearer),
               verifier: TokenVerifier = Depends(get_token_verifier)):
    if creds is None:
        raise HTTPException(401, "missing token")
    return verifier.verify(creds.credentials)


def get_roles(claims):
    return claims.get("realm_access", {}).get("roles", [])


def provision_user(db, claims):
    sub = claims["sub"]
    user = db.scalar(select(User).where(User.keycloak_id == sub))
    if user is None:
        user = User(keycloak_id=sub, username=claims.get("preferred_username", sub))
        db.add(user)
        try:
            db.commit()
        except IntegrityError:
            # another replica created the same user at the same time, keycloak_id is unique
            db.rollback()
            user = db.scalar(select(User).where(User.keycloak_id == sub))
    # roles are managed in keycloak, we copy them on every request
    user.username = claims.get("preferred_username", sub)
    user.email = claims.get("email")
    user.full_name = claims.get("name")
    user.role = best_role(get_roles(claims))
    user.last_login_at = datetime.now(timezone.utc)
    db.commit()
    return user


def get_current_user(claims=Depends(get_claims), db: Session = Depends(get_db)):
    roles = get_roles(claims)
    if "sensor" in roles and not {"skier", "dispatcher", "admin"} & set(roles):
        raise HTTPException(403, "sensors have no profile")
    return provision_user(db, claims)


def require_roles(*allowed):
    def checker(user: User = Depends(get_current_user)):
        if user.role not in allowed:
            raise HTTPException(403, "forbidden")
        return user
    return checker


def require_sensor_or_roles(*allowed):
    def checker(claims=Depends(get_claims), db: Session = Depends(get_db)):
        roles = get_roles(claims)
        if "sensor" in roles:
            return claims
        if best_role(roles) in allowed:
            provision_user(db, claims)
            return claims
        raise HTTPException(403, "forbidden")
    return checker
