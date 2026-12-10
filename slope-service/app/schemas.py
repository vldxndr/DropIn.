"""Scheme Pydantic: validarea datelor de intrare si forma raspunsurilor REST."""
from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field

from .models import Difficulty, LiftStatus, LiftType, Role, TurnstileDirection


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# ---------- Statiuni / partii / instalatii ----------
class SlopeOut(ORMModel):
    id: int
    name: str
    difficulty: Difficulty
    length_m: int
    is_open: bool
    version: int
    updated_at: datetime


class LiftOut(ORMModel):
    id: int
    name: str
    type: LiftType
    capacity_per_hour: int
    status: LiftStatus
    version: int
    updated_at: datetime


class ResortSummary(ORMModel):
    id: int
    name: str
    location: str
    altitude_min_m: int
    altitude_max_m: int
    current_occupancy: int
    max_capacity: int
    open_slopes: int
    total_slopes: int
    operational_lifts: int
    total_lifts: int


class ResortDetail(ORMModel):
    id: int
    name: str
    location: str
    altitude_min_m: int
    altitude_max_m: int
    current_occupancy: int
    max_capacity: int
    slopes: List[SlopeOut]
    lifts: List[LiftOut]


# ---------- Actualizare stare (dispecer) ----------
class SlopeStatusUpdate(BaseModel):
    id: int
    is_open: bool
    # Versiunea pe care dispecerul a vazut-o ultima data (optimistic locking).
    expected_version: int = Field(..., ge=1)


class LiftStatusUpdate(BaseModel):
    id: int
    status: LiftStatus
    expected_version: int = Field(..., ge=1)


class StatusUpdateRequest(BaseModel):
    slopes: List[SlopeStatusUpdate] = Field(default_factory=list)
    lifts: List[LiftStatusUpdate] = Field(default_factory=list)


# ---------- Meteo ----------
class WeatherIn(BaseModel):
    temperature_c: float = Field(..., ge=-60, le=45)
    snow_depth_cm: int = Field(..., ge=0, le=1500)
    wind_kmh: float = Field(..., ge=0, le=300)
    conditions: str = Field(..., min_length=2, max_length=64, examples=["ninsoare"])


class WeatherOut(ORMModel):
    id: int
    resort_id: int
    temperature_c: float
    snow_depth_cm: int
    wind_kmh: float
    conditions: str
    recorded_at: datetime
    validated_by: Optional[int]


class WeatherResponse(BaseModel):
    resort_id: int
    current: Optional[WeatherOut]
    history: List[WeatherOut]


# ---------- Afluenta (turnicheti) ----------
class OccupancyIn(BaseModel):
    event_id: str = Field(..., min_length=1, max_length=64, description="ID unic generat de senzor (idempotenta)")
    turnstile_id: str = Field(..., min_length=1, max_length=64)
    direction: TurnstileDirection
    count: int = Field(1, ge=1, le=500)


class OccupancyOut(BaseModel):
    resort_id: int
    event_id: str
    duplicate: bool
    current_occupancy: int


# ---------- Utilizatori ----------
class UserOut(ORMModel):
    id: int
    keycloak_id: str
    username: str
    email: Optional[str]
    full_name: Optional[str]
    role: Role
    created_at: datetime
    last_login_at: datetime
    favorite_resort_ids: List[int] = Field(default_factory=list)
