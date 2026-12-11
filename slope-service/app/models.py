import enum
from datetime import datetime, timezone
from typing import List, Optional

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Integer,
    String,
    Table,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .db import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Role(str, enum.Enum):
    # roles come from keycloak, we only copy them

    SKIER = "skier"
    DISPATCHER = "dispatcher"
    ADMIN = "admin"


class Difficulty(str, enum.Enum):
    GREEN = "green"   # beginners
    BLUE = "blue"     # easy
    RED = "red"       # medium
    BLACK = "black"   # hard


class LiftType(str, enum.Enum):
    CHAIRLIFT = "chairlift"
    GONDOLA = "gondola"
    CABLE_CAR = "cable_car"
    SKI_TOW = "ski_tow"


class LiftStatus(str, enum.Enum):
    OPERATIONAL = "operational"
    STOPPED = "stopped"
    MAINTENANCE = "maintenance"


class TurnstileDirection(str, enum.Enum):
    IN = "in"
    OUT = "out"


# favorites table, users and resorts
user_favorites = Table(
    "user_favorites",
    Base.metadata,
    Column("user_id", ForeignKey("users.id", ondelete="CASCADE"), primary_key=True),
    Column("resort_id", ForeignKey("resorts.id", ondelete="CASCADE"), primary_key=True),
)


class User(Base):
    # local profile, created from the keycloak token

    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    keycloak_id: Mapped[str] = mapped_column(String(64), unique=True, index=True)  # the sub claim from the token
    username: Mapped[str] = mapped_column(String(255))
    email: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    full_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    role: Mapped[Role] = mapped_column(Enum(Role, native_enum=False, length=20), default=Role.SKIER)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    last_login_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    favorites: Mapped[List["Resort"]] = relationship(secondary=user_favorites, lazy="selectin")


class Resort(Base):
    __tablename__ = "resorts"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(255), unique=True)
    location: Mapped[str] = mapped_column(String(255))
    altitude_min_m: Mapped[int] = mapped_column(Integer)
    altitude_max_m: Mapped[int] = mapped_column(Integer)
    # updated atomically by turnstile events
    current_occupancy: Mapped[int] = mapped_column(Integer, default=0)
    max_capacity: Mapped[int] = mapped_column(Integer, default=5000)

    slopes: Mapped[List["Slope"]] = relationship(back_populates="resort", lazy="selectin", order_by="Slope.id")
    lifts: Mapped[List["Lift"]] = relationship(back_populates="resort", lazy="selectin", order_by="Lift.id")


class Slope(Base):
    __tablename__ = "slopes"

    id: Mapped[int] = mapped_column(primary_key=True)
    resort_id: Mapped[int] = mapped_column(ForeignKey("resorts.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(255))
    difficulty: Mapped[Difficulty] = mapped_column(Enum(Difficulty, native_enum=False, length=10))
    length_m: Mapped[int] = mapped_column(Integer)
    is_open: Mapped[bool] = mapped_column(Boolean, default=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)
    # optimistic locking, every update checks and bumps this so the slower dispatcher gets 409
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)

    resort: Mapped["Resort"] = relationship(back_populates="slopes")

    __mapper_args__ = {"version_id_col": version}


class Lift(Base):
    __tablename__ = "lifts"

    id: Mapped[int] = mapped_column(primary_key=True)
    resort_id: Mapped[int] = mapped_column(ForeignKey("resorts.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(255))
    type: Mapped[LiftType] = mapped_column(Enum(LiftType, native_enum=False, length=20))
    capacity_per_hour: Mapped[int] = mapped_column(Integer)
    status: Mapped[LiftStatus] = mapped_column(
        Enum(LiftStatus, native_enum=False, length=20), default=LiftStatus.STOPPED
    )
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)

    resort: Mapped["Resort"] = relationship(back_populates="lifts")

    __mapper_args__ = {"version_id_col": version}


class WeatherReading(Base):
    __tablename__ = "weather_readings"

    id: Mapped[int] = mapped_column(primary_key=True)
    resort_id: Mapped[int] = mapped_column(ForeignKey("resorts.id", ondelete="CASCADE"), index=True)
    temperature_c: Mapped[float] = mapped_column(Float)
    snow_depth_cm: Mapped[int] = mapped_column(Integer)
    wind_kmh: Mapped[float] = mapped_column(Float)
    conditions: Mapped[str] = mapped_column(String(64))
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    validated_by: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id"), nullable=True)


class OccupancyEvent(Base):
    # unique event_id so a retried event is only counted once

    __tablename__ = "occupancy_events"
    __table_args__ = (UniqueConstraint("event_id", name="uq_occupancy_event_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    event_id: Mapped[str] = mapped_column(String(64))
    resort_id: Mapped[int] = mapped_column(ForeignKey("resorts.id", ondelete="CASCADE"), index=True)
    turnstile_id: Mapped[str] = mapped_column(String(64))
    direction: Mapped[TurnstileDirection] = mapped_column(Enum(TurnstileDirection, native_enum=False, length=5))
    count: Mapped[int] = mapped_column(Integer)
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
