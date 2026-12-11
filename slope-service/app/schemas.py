from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, ConfigDict

from .models import Difficulty, LiftStatus, LiftType, Role, TurnstileDirection


class SlopeOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    difficulty: Difficulty
    length_m: int
    is_open: bool
    version: int


class LiftOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    type: LiftType
    capacity_per_hour: int
    status: LiftStatus
    version: int


class ResortSummary(BaseModel):
    id: int
    name: str
    location: str
    current_occupancy: int
    max_capacity: int
    open_slopes: int
    total_slopes: int
    running_lifts: int
    total_lifts: int


class ResortDetail(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    location: str
    altitude_min_m: int
    altitude_max_m: int
    current_occupancy: int
    max_capacity: int
    slopes: List[SlopeOut]
    lifts: List[LiftOut]


class SlopeUpdate(BaseModel):
    id: int
    is_open: bool
    expected_version: int


class LiftUpdate(BaseModel):
    id: int
    status: LiftStatus
    expected_version: int


class StatusUpdateRequest(BaseModel):
    slopes: List[SlopeUpdate] = []
    lifts: List[LiftUpdate] = []


class WeatherIn(BaseModel):
    temperature_c: float
    snow_depth_cm: int
    wind_kmh: float
    conditions: str


class WeatherOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    temperature_c: float
    snow_depth_cm: int
    wind_kmh: float
    conditions: str
    recorded_at: datetime
    validated_by: Optional[int]


class OccupancyIn(BaseModel):
    event_id: str
    turnstile_id: str
    direction: TurnstileDirection
    count: int = 1


class OccupancyOut(BaseModel):
    event_id: str
    duplicate: bool
    current_occupancy: int


class UserOut(BaseModel):
    id: int
    username: str
    email: Optional[str]
    role: Role
    favorites: List[int]
