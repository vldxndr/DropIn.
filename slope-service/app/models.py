import enum
from datetime import datetime

from sqlalchemy import Boolean, Column, DateTime, Enum, Float, ForeignKey, Integer, String, Table
from sqlalchemy.orm import relationship

from .db import Base


class Role(str, enum.Enum):
    SKIER = "skier"
    DISPATCHER = "dispatcher"
    ADMIN = "admin"


class Difficulty(str, enum.Enum):
    GREEN = "green"
    BLUE = "blue"
    RED = "red"
    BLACK = "black"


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


user_favorites = Table(
    "user_favorites",
    Base.metadata,
    Column("user_id", ForeignKey("users.id"), primary_key=True),
    Column("resort_id", ForeignKey("resorts.id"), primary_key=True),
)


class User(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True)
    keycloak_id = Column(String, unique=True, nullable=False)
    username = Column(String, nullable=False)
    email = Column(String)
    full_name = Column(String)
    role = Column(Enum(Role, native_enum=False), nullable=False, default=Role.SKIER)
    created_at = Column(DateTime, nullable=False, default=datetime.now)
    last_login_at = Column(DateTime, nullable=False, default=datetime.now)
    favorites = relationship("Resort", secondary=user_favorites, lazy="selectin")


class Resort(Base):
    __tablename__ = "resorts"
    id = Column(Integer, primary_key=True)
    name = Column(String, unique=True, nullable=False)
    location = Column(String, nullable=False)
    altitude_min_m = Column(Integer, nullable=False)
    altitude_max_m = Column(Integer, nullable=False)
    current_occupancy = Column(Integer, nullable=False, default=0)
    max_capacity = Column(Integer, nullable=False)
    slopes = relationship("Slope", back_populates="resort", lazy="selectin", order_by="Slope.id")
    lifts = relationship("Lift", back_populates="resort", lazy="selectin", order_by="Lift.id")


class Slope(Base):
    __tablename__ = "slopes"
    id = Column(Integer, primary_key=True)
    resort_id = Column(ForeignKey("resorts.id"), nullable=False)
    name = Column(String, nullable=False)
    difficulty = Column(Enum(Difficulty, native_enum=False), nullable=False)
    length_m = Column(Integer, nullable=False)
    is_open = Column(Boolean, nullable=False, default=False)
    updated_at = Column(DateTime, nullable=False, default=datetime.now, onupdate=datetime.now)
    # sqlalchemy checks and increases this on every update (optimistic locking)
    version = Column(Integer, nullable=False)
    resort = relationship("Resort", back_populates="slopes")
    __mapper_args__ = {"version_id_col": version}


class Lift(Base):
    __tablename__ = "lifts"
    id = Column(Integer, primary_key=True)
    resort_id = Column(ForeignKey("resorts.id"), nullable=False)
    name = Column(String, nullable=False)
    type = Column(Enum(LiftType, native_enum=False), nullable=False)
    capacity_per_hour = Column(Integer, nullable=False)
    status = Column(Enum(LiftStatus, native_enum=False), nullable=False, default=LiftStatus.STOPPED)
    updated_at = Column(DateTime, nullable=False, default=datetime.now, onupdate=datetime.now)
    version = Column(Integer, nullable=False)
    resort = relationship("Resort", back_populates="lifts")
    __mapper_args__ = {"version_id_col": version}


class WeatherReading(Base):
    __tablename__ = "weather_readings"
    id = Column(Integer, primary_key=True)
    resort_id = Column(ForeignKey("resorts.id"), nullable=False)
    temperature_c = Column(Float, nullable=False)
    snow_depth_cm = Column(Integer, nullable=False)
    wind_kmh = Column(Float, nullable=False)
    conditions = Column(String, nullable=False)
    recorded_at = Column(DateTime, nullable=False, default=datetime.now)
    validated_by = Column(ForeignKey("users.id"))


class OccupancyEvent(Base):
    __tablename__ = "occupancy_events"
    id = Column(Integer, primary_key=True)
    # unique so a sensor retry is only counted once
    event_id = Column(String, unique=True, nullable=False)
    resort_id = Column(ForeignKey("resorts.id"), nullable=False)
    turnstile_id = Column(String, nullable=False)
    direction = Column(Enum(TurnstileDirection, native_enum=False), nullable=False)
    count = Column(Integer, nullable=False)
    recorded_at = Column(DateTime, nullable=False, default=datetime.now)
