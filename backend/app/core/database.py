import os
from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base, sessionmaker

load_dotenv()

SQLALCHEMY_DATABASE_URL = os.getenv("DATABASE_URL")

if not SQLALCHEMY_DATABASE_URL:
    raise ValueError("DATABASE_URL is missing from the .env file!")

engine = create_engine(
    SQLALCHEMY_DATABASE_URL,
    pool_size=10,        # permanent connections kept alive
    max_overflow=20,     # extra connections allowed under burst
    pool_pre_ping=True,  # detect and discard stale connections before use
    pool_recycle=1800,   # recycle connections every 30 min (avoids hosted-DB timeouts)
)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
