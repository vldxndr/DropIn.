"""Modulul de profil utilizator (management-ul rolurilor)."""
from typing import List

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import delete, insert, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..auth import get_current_user, require_roles
from ..db import get_db
from ..models import Resort, Role, User, user_favorites
from ..schemas import UserOut

router = APIRouter(prefix="/users", tags=["users"])


def _to_out(user: User) -> UserOut:
    out = UserOut.model_validate(user)
    out.favorite_resort_ids = sorted(r.id for r in user.favorites)
    return out


@router.get("/me", response_model=UserOut, summary="Profilul meu (creat automat la primul request)")
def me(user: User = Depends(get_current_user)):
    return _to_out(user)


@router.put(
    "/me/favorites/{resort_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Adauga statiune la favorite (idempotent)",
)
def add_favorite(resort_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if db.get(Resort, resort_id) is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"Statiunea {resort_id} nu exista")
    try:
        db.execute(insert(user_favorites).values(user_id=user.id, resort_id=resort_id))
        db.commit()
    except IntegrityError:
        # Deja la favorite (sau doua PUT-uri simultane) - PUT este idempotent, deci OK.
        db.rollback()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.delete("/me/favorites/{resort_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Sterge de la favorite")
def remove_favorite(resort_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    db.execute(
        delete(user_favorites).where(user_favorites.c.user_id == user.id, user_favorites.c.resort_id == resort_id)
    )
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("", response_model=List[UserOut], summary="Lista utilizatorilor (Admin)")
def list_users(db: Session = Depends(get_db), _: User = Depends(require_roles(Role.ADMIN))):
    return [_to_out(u) for u in db.scalars(select(User).order_by(User.id)).all()]
