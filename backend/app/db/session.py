from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app.core.config import settings

engine = create_engine(
    settings.normalized_database_url,
    pool_pre_ping=True,
    pool_size=max(1, settings.DB_POOL_SIZE),
    max_overflow=max(0, settings.DB_MAX_OVERFLOW),
    pool_recycle=max(60, settings.DB_POOL_RECYCLE),
)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
