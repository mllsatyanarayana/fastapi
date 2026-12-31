import os
from threading import Lock

from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

engine: Engine | None = None
_engine_lock = Lock()

SessionFactory: sessionmaker[Session] = sessionmaker(
    class_=Session,
    autoflush=False,
    expire_on_commit=False,
)


def get_engine() -> Engine:
    global engine

    if engine is None:
        with _engine_lock:
            if engine is None:
                database_url = os.environ.get("DATABASE_URL")
                if not database_url:
                    raise RuntimeError("DATABASE_URL environment variable must be set")
                engine = create_engine(
                    database_url,
                    pool_size=5,
                    max_overflow=5,
                    pool_timeout=30,
                    pool_recycle=1800,
                    pool_pre_ping=True,
                )
                SessionFactory.configure(bind=engine)
    return engine
