from fastapi import FastAPI
from app.core.database import engine, Base
from app.api import users
from app.models import *
from app.models.Agency import Agency
from app.models.Client import Client
from app.models.User import User


Base.metadata.create_all(bind=engine)

app = FastAPI(title="Ad agency analyzer API")

app.include_router(users.router)
@app.get("/")
def health_check():
    return {"status": "TF39 Engine is running and connected!"}