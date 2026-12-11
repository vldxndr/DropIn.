from typing import List

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from sqlalchemy.orm.exc import StaleDataError

from ..auth import require_roles, require_sensor_or_roles
from ..db import get_db
from ..models import Lift, LiftStatus, OccupancyEvent, Resort, Role, Slope, User, WeatherReading
from ..schemas import OccupancyIn, OccupancyOut, ResortDetail, ResortSummary, StatusUpdateRequest, WeatherIn, WeatherOut

router = APIRouter(prefix="/resorts", tags=["resorts"])

STAFF = (Role.DISPATCHER, Role.ADMIN)


def get_resort(db, resort_id):
    resort = db.get(Resort, resort_id)
    if resort is None:
        raise HTTPException(404, "resort not found")
    return resort


@router.get("", response_model=List[ResortSummary])
def list_resorts(db: Session = Depends(get_db)):
    result = []
    for r in db.scalars(select(Resort).order_by(Resort.id)):
        result.append(ResortSummary(
            id=r.id,
            name=r.name,
            location=r.location,
            current_occupancy=r.current_occupancy,
            max_capacity=r.max_capacity,
            open_slopes=len([s for s in r.slopes if s.is_open]),
            total_slopes=len(r.slopes),
            running_lifts=len([l for l in r.lifts if l.status == LiftStatus.OPERATIONAL]),
            total_lifts=len(r.lifts),
        ))
    return result


@router.get("/{resort_id}", response_model=ResortDetail)
def resort_detail(resort_id: int, db: Session = Depends(get_db)):
    return get_resort(db, resort_id)


@router.get("/{resort_id}/weather", response_model=List[WeatherOut])
def get_weather(resort_id: int, db: Session = Depends(get_db)):
    get_resort(db, resort_id)
    q = select(WeatherReading).where(WeatherReading.resort_id == resort_id).order_by(WeatherReading.id.desc()).limit(10)
    return db.scalars(q).all()


@router.post("/{resort_id}/weather", response_model=WeatherOut, status_code=201)
def add_weather(resort_id: int, body: WeatherIn, db: Session = Depends(get_db),
                user: User = Depends(require_roles(*STAFF))):
    get_resort(db, resort_id)
    reading = WeatherReading(resort_id=resort_id, validated_by=user.id, **body.model_dump())
    db.add(reading)
    db.commit()
    return reading


@router.post("/{resort_id}/status", response_model=ResortDetail)
def update_status(resort_id: int, body: StatusUpdateRequest, db: Session = Depends(get_db),
                  user: User = Depends(require_roles(*STAFF))):
    resort = get_resort(db, resort_id)
    # optimistic locking, if the version the client sent is old we return 409 and change nothing
    try:
        for upd in body.slopes:
            slope = db.get(Slope, upd.id)
            if slope is None or slope.resort_id != resort_id:
                raise HTTPException(404, "slope not found")
            if slope.version != upd.expected_version:
                raise HTTPException(409, "version conflict")
            slope.is_open = upd.is_open
        for upd in body.lifts:
            lift = db.get(Lift, upd.id)
            if lift is None or lift.resort_id != resort_id:
                raise HTTPException(404, "lift not found")
            if lift.version != upd.expected_version:
                raise HTTPException(409, "version conflict")
            lift.status = upd.status
        db.commit()
    except HTTPException:
        db.rollback()
        raise
    except StaleDataError:
        db.rollback()
        raise HTTPException(409, "version conflict")
    db.refresh(resort)
    return resort


@router.post("/{resort_id}/occupancy", response_model=OccupancyOut, status_code=201)
def add_occupancy(resort_id: int, body: OccupancyIn, response: Response, db: Session = Depends(get_db),
                  _=Depends(require_sensor_or_roles(*STAFF))):
    get_resort(db, resort_id)
    try:
        db.add(OccupancyEvent(resort_id=resort_id, **body.model_dump()))
        db.flush()
    except IntegrityError:
        # event_id already exists, it's a retry so we don't count it again
        db.rollback()
        response.status_code = 200
        count = db.scalar(select(Resort.current_occupancy).where(Resort.id == resort_id))
        return OccupancyOut(event_id=body.event_id, duplicate=True, current_occupancy=count)

    delta = body.count if body.direction == "in" else -body.count
    # the + happens in sql so two replicas can't overwrite each other
    count = db.execute(
        update(Resort).where(Resort.id == resort_id)
        .values(current_occupancy=Resort.current_occupancy + delta)
        .returning(Resort.current_occupancy)
    ).scalar_one()
    db.commit()
    return OccupancyOut(event_id=body.event_id, duplicate=False, current_occupancy=count)
