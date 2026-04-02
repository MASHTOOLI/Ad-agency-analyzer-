from fastapi import FastAPI
from app.core.database import engine, Base


from app.models.agency import Agency
from app.models.client import Client
from app.models.user import User


Base.metadata.create_all(bind=engine)

app = FastAPI(title="Ad agency analyzer API")

@app.get("/")
def health_check():
    return {"status": "TF39 Engine is running and connected!"}