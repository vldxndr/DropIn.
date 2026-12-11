import time

from sqlalchemy import create_engine, text
from sqlalchemy.orm import declarative_base, sessionmaker

from . import config

if config.DATABASE_URL.startswith("sqlite"):
    engine = create_engine(config.DATABASE_URL, connect_args={"check_same_thread": False})
else:
    engine = create_engine(config.DATABASE_URL, pool_pre_ping=True)

SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)
Base = declarative_base()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def wait_for_db():
    # swarm starts everything at once, so the db might not be ready yet
    for i in range(30):
        try:
            with engine.connect() as conn:
                conn.execute(text("SELECT 1"))
            return
        except Exception as e:
            print("waiting for db:", e, flush=True)
            time.sleep(2)
    raise RuntimeError("database not available")


def init_db():
    from . import models
    from .seed import seed_demo_data

    with engine.begin() as conn:
        # the 3 replicas start at the same time, the lock makes them create the tables one by one
        conn.execute(text("SELECT pg_advisory_xact_lock(1)"))
        Base.metadata.create_all(bind=conn)
        seed_demo_data(conn)
