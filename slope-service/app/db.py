"""Conexiunea la baza de date prin SQLAlchemy (ORM)."""
import logging
import time

from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from .config import get_settings

log = logging.getLogger(__name__)

# Id arbitrar pentru advisory lock-ul Postgres folosit la initializarea schemei.
SCHEMA_INIT_LOCK_ID = 424242


class Base(DeclarativeBase):
    pass


def make_engine(url: str) -> Engine:
    if url.startswith("sqlite"):
        from sqlalchemy.pool import StaticPool

        return create_engine(url, connect_args={"check_same_thread": False}, poolclass=StaticPool)
    # pool_pre_ping: detecteaza conexiunile moarte (ex. dupa restart-ul DB-ului in Swarm)
    return create_engine(url, pool_pre_ping=True, pool_size=5, max_overflow=10)


engine = make_engine(get_settings().database_url)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def get_db():
    """Dependency FastAPI: o sesiune per request, inchisa la final."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def wait_for_db(max_attempts: int = 30, delay: float = 2.0) -> None:
    """In Swarm nu exista depends_on cu conditii, asa ca asteptam activ DB-ul."""
    for attempt in range(1, max_attempts + 1):
        try:
            with engine.connect() as conn:
                conn.execute(text("SELECT 1"))
            return
        except Exception as exc:  # noqa: BLE001
            log.warning("DB indisponibil (incercarea %d/%d): %s", attempt, max_attempts, exc)
            time.sleep(delay)
    raise RuntimeError("Nu m-am putut conecta la baza de date")


def init_schema(seed_fn=None) -> None:
    """Creeaza tabelele + datele demo O SINGURA DATA, chiar daca pornesc 3 replici simultan.

    Fiecare replica incearca la pornire sa creeze schema. Fara sincronizare,
    doua replici ar putea rula CREATE TABLE / INSERT seed in paralel -> erori
    sau date duplicate. Folosim un advisory lock Postgres: doar o replica
    intra in sectiunea critica, celelalte asteapta, apoi vad ca totul exista.
    """
    is_postgres = engine.dialect.name == "postgresql"
    with engine.begin() as conn:
        if is_postgres:
            conn.execute(text("SELECT pg_advisory_xact_lock(:id)"), {"id": SCHEMA_INIT_LOCK_ID})
        Base.metadata.create_all(bind=conn)
        if seed_fn is not None:
            seed_fn(conn)
    # lock-ul "xact" se elibereaza automat la commit-ul tranzactiei
