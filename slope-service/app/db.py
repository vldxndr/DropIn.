import logging
import time

from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from .config import get_settings

log = logging.getLogger(__name__)

# any number works, all replicas just need the same one
SCHEMA_INIT_LOCK_ID = 424242


class Base(DeclarativeBase):
    pass


def make_engine(url: str) -> Engine:
    if url.startswith("sqlite"):
        from sqlalchemy.pool import StaticPool

        return create_engine(url, connect_args={"check_same_thread": False}, poolclass=StaticPool)
    # pool_pre_ping drops dead connections after a db restart
    return create_engine(url, pool_pre_ping=True, pool_size=5, max_overflow=10)


engine = make_engine(get_settings().database_url)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def get_db():
    # one db session per request, closed at the end
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def wait_for_db(max_attempts: int = 30, delay: float = 2.0) -> None:
    # swarm can't wait for a healthy db, so we keep trying
    for attempt in range(1, max_attempts + 1):
        try:
            with engine.connect() as conn:
                conn.execute(text("SELECT 1"))
            return
        except Exception as exc:  # noqa: BLE001
            log.warning("DB not up yet (try %d/%d): %s", attempt, max_attempts, exc)
            time.sleep(delay)
    raise RuntimeError("Gave up waiting for the database")


def init_schema(seed_fn=None) -> None:
    # advisory lock so only one replica creates the tables and seed data
    is_postgres = engine.dialect.name == "postgresql"
    with engine.begin() as conn:
        if is_postgres:
            conn.execute(text("SELECT pg_advisory_xact_lock(:id)"), {"id": SCHEMA_INIT_LOCK_ID})
        Base.metadata.create_all(bind=conn)
        if seed_fn is not None:
            seed_fn(conn)
    # the lock is released on commit
