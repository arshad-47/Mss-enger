from sqlalchemy import create_engine
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker

import os

if not os.path.exists("./backend_data"):
    os.makedirs("./backend_data")

SQLALCHEMY_DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://evolution:evolution@postgres:5432/chatblast")

engine = create_engine(
    SQLALCHEMY_DATABASE_URL
)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base = declarative_base()

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
