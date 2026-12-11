from typing import List

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy import delete, insert, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..auth import get_current_user, require_roles
from ..db import get_db
from ..models import Resort, Role, User, user_favorites
from ..schemas import UserOut

router = APIRouter(prefix="/users", tags=["users"])


def to_out(user):
    return UserOut(id=user.id, username=user.username, email=user.email, role=user.role,
                   favorites=sorted(r.id for r in user.favorites))


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(get_current_user)):
    return to_out(user)


@router.put("/me/favorites/{resort_id}", status_code=204)
def add_favorite(resort_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if db.get(Resort, resort_id) is None:
        raise HTTPException(404, "resort not found")
    try:
        db.execute(insert(user_favorites).values(user_id=user.id, resort_id=resort_id))
        db.commit()
    except IntegrityError:
        # already in favorites
        db.rollback()
    return Response(status_code=204)


@router.delete("/me/favorites/{resort_id}", status_code=204)
def remove_favorite(resort_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    db.execute(delete(user_favorites).where(user_favorites.c.user_id == user.id,
                                            user_favorites.c.resort_id == resort_id))
    db.commit()
    return Response(status_code=204)


@router.get("", response_model=List[UserOut])
def list_users(db: Session = Depends(get_db), _=Depends(require_roles(Role.ADMIN))):
    return [to_out(u) for u in db.scalars(select(User).order_by(User.id))]
