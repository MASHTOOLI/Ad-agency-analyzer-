from fastapi import FastAPI
from app.core.database import engine, Base
from app.core.config import settings
from app.api import users, agencies, clients, competitors, ai_analyses
from app.api import metrics
from app.api import engine as engine_router
from app.middleware.idempotency import IdempotencyMiddleware
from app.models import *
from app.models.Agency import Agency
from app.models.Client import Client
from app.models.User import User


Base.metadata.create_all(bind=engine)

app = FastAPI(title="Ad agency analyzer API")

# ── Idempotency middleware (must be added before routers) ─────────────────────
app.add_middleware(
    IdempotencyMiddleware,
    secret=settings.secret_key.get_secret_value(),
    algorithm=settings.algorithm,
)

app.include_router(users.router)
app.include_router(agencies.router)
app.include_router(clients.router)
app.include_router(competitors.router)
app.include_router(ai_analyses.router)
app.include_router(metrics.router)
app.include_router(engine_router.router)

@app.get("/")
def health_check():
    return {"status": "TF39 Engine is running and connected!"}