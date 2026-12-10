"""Rutele pentru statiuni, partii, instalatii, meteo si afluenta."""
from typing import List

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import case, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from sqlalchemy.orm.exc import StaleDataError

from ..auth import TokenData, require_roles, require_sensor_or_roles
from ..db import get_db
from ..models import Lift, LiftStatus, OccupancyEvent, Resort, Role, Slope, TurnstileDirection, User, WeatherReading
from ..schemas import (
    OccupancyIn,
    OccupancyOut,
    ResortDetail,
    ResortSummary,
    StatusUpdateRequest,
    WeatherIn,
    WeatherOut,
    WeatherResponse,
)

router = APIRouter(prefix="/resorts", tags=["resorts"])

STAFF = (Role.DISPATCHER, Role.ADMIN)


def _get_resort_or_404(db: Session, resort_id: int) -> Resort:
    resort = db.get(Resort, resort_id)
    if resort is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"Statiunea {resort_id} nu exista")
    return resort


def _summary(resort: Resort) -> ResortSummary:
    return ResortSummary(
        id=resort.id,
        name=resort.name,
        location=resort.location,
        altitude_min_m=resort.altitude_min_m,
        altitude_max_m=resort.altitude_max_m,
        current_occupancy=resort.current_occupancy,
        max_capacity=resort.max_capacity,
        open_slopes=sum(1 for s in resort.slopes if s.is_open),
        total_slopes=len(resort.slopes),
        operational_lifts=sum(1 for l in resort.lifts if l.status == LiftStatus.OPERATIONAL),
        total_lifts=len(resort.lifts),
    )


# 1. GET /api/v1/resorts  (public - Vizitator)
@router.get("", response_model=List[ResortSummary], summary="Lista statiunilor si starea partiilor/instalatiilor")
def list_resorts(db: Session = Depends(get_db)):
    resorts = db.scalars(select(Resort).order_by(Resort.id)).all()
    return [_summary(r) for r in resorts]


@router.get("/{resort_id}", response_model=ResortDetail, summary="Detaliile unei statiuni")
def get_resort(resort_id: int, db: Session = Depends(get_db)):
    return _get_resort_or_404(db, resort_id)


# 2. GET /api/v1/resorts/{id}/weather  (public)
@router.get("/{resort_id}/weather", response_model=WeatherResponse, summary="Meteo si strat de zapada")
def get_weather(resort_id: int, limit: int = Query(10, ge=1, le=100), db: Session = Depends(get_db)):
    _get_resort_or_404(db, resort_id)
    readings = db.scalars(
        select(WeatherReading)
        .where(WeatherReading.resort_id == resort_id)
        .order_by(WeatherReading.recorded_at.desc(), WeatherReading.id.desc())
        .limit(limit)
    ).all()
    history = [WeatherOut.model_validate(r) for r in readings]
    return WeatherResponse(resort_id=resort_id, current=history[0] if history else None, history=history)


@router.post(
    "/{resort_id}/weather",
    response_model=WeatherOut,
    status_code=status.HTTP_201_CREATED,
    summary="Adaugare/validare citire meteo (Dispecer)",
)
def add_weather(
    resort_id: int,
    body: WeatherIn,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles(*STAFF)),
):
    _get_resort_or_404(db, resort_id)
    reading = WeatherReading(resort_id=resort_id, validated_by=user.id, **body.model_dump())
    db.add(reading)
    db.commit()
    return reading


# 3. POST /api/v1/resorts/{id}/status  (Dispecer / Admin)
@router.post("/{resort_id}/status", response_model=ResortDetail, summary="Actualizare stare partii si instalatii")
def update_status(
    resort_id: int,
    body: StatusUpdateRequest,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles(*STAFF)),
):
    """Actualizare tranzactionala (totul sau nimic) cu optimistic locking.

    Clientul trimite versiunea pe care a citit-o. Daca intre timp alt dispecer
    (posibil servit de alta replica) a modificat aceeasi partie/instalatie,
    versiunea nu mai corespunde => 409 Conflict si NIMIC din request nu se aplica.
    Chiar daca doua request-uri trec simultan de verificarea de mai jos,
    SQLAlchemy face UPDATE ... WHERE id=:id AND version=:v; al doilea UPDATE
    afecteaza 0 randuri => StaleDataError => 409.
    """
    if not body.slopes and not body.lifts:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Nu exista nicio modificare in request")
    resort = _get_resort_or_404(db, resort_id)

    def check(entity, kind: str, entity_id: int, expected: int):
        if entity is None or entity.resort_id != resort_id:
            raise HTTPException(status.HTTP_404_NOT_FOUND, f"{kind} {entity_id} nu apartine statiunii {resort_id}")
        if entity.version != expected:
            raise HTTPException(
                status.HTTP_409_CONFLICT,
                f"{kind} {entity_id} a fost modificat(a) intre timp "
                f"(versiune curenta {entity.version}, trimisa {expected}). Reincarcati datele.",
            )

    try:
        for upd in body.slopes:
            slope = db.get(Slope, upd.id)
            check(slope, "Partia", upd.id, upd.expected_version)
            slope.is_open = upd.is_open
        for upd in body.lifts:
            lift = db.get(Lift, upd.id)
            check(lift, "Instalatia", upd.id, upd.expected_version)
            lift.status = upd.status
        db.commit()
    except HTTPException:
        db.rollback()
        raise
    except StaleDataError:
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "Modificare concurenta detectata. Reincarcati datele.")

    db.refresh(resort)
    return resort


# 4. POST /api/v1/resorts/{id}/occupancy  (Senzor turnichet / Dispecer)
@router.post(
    "/{resort_id}/occupancy",
    response_model=OccupancyOut,
    status_code=status.HTTP_201_CREATED,
    summary="Ingestie eveniment de la turnichet",
    responses={200: {"description": "Eveniment duplicat - ignorat (idempotent)"}},
)
def ingest_occupancy(
    resort_id: int,
    body: OccupancyIn,
    response: Response,
    db: Session = Depends(get_db),
    _: TokenData = Depends(require_sensor_or_roles(*STAFF)),
):
    """Ingestie concurenta si idempotenta.

    - Mai multi senzori trimit simultan, iar cererile sunt distribuite pe replici.
      Un "read-modify-write" in Python (citesc 100, adun 1, scriu 101) ar pierde
      actualizari. Folosim un UPDATE atomic in SQL:
          UPDATE resorts SET current_occupancy = current_occupancy + :delta
      Postgres serializeaza scrierile pe acelasi rand (row lock).
    - Evenimentul si actualizarea contorului sunt in ACEEASI tranzactie.
    - event_id este UNIC: un retry al aceluiasi eveniment este detectat si ignorat.
    """
    _get_resort_or_404(db, resort_id)
    delta = body.count if body.direction == TurnstileDirection.IN else -body.count

    try:
        db.add(OccupancyEvent(resort_id=resort_id, **body.model_dump()))
        db.flush()  # INSERT acum -> daca event_id exista deja, primim IntegrityError
    except IntegrityError:
        db.rollback()
        current = db.scalar(select(Resort.current_occupancy).where(Resort.id == resort_id))
        response.status_code = status.HTTP_200_OK
        return OccupancyOut(resort_id=resort_id, event_id=body.event_id, duplicate=True, current_occupancy=current)

    new_value = Resort.current_occupancy + delta
    current = db.execute(
        update(Resort)
        .where(Resort.id == resort_id)
        .values(current_occupancy=case((new_value < 0, 0), else_=new_value))  # nu scade sub 0
        .returning(Resort.current_occupancy)
    ).scalar_one()
    db.commit()
    return OccupancyOut(resort_id=resort_id, event_id=body.event_id, duplicate=False, current_occupancy=current)
