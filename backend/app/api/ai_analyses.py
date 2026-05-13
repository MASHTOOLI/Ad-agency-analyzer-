import uuid
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.models.AIAnalysis import AIAnalysis
from app.models.Client import Client
from app.schemas.pydanticschema import AIAnalysisCreate, AIAnalysisResponse
from app.api.deps import get_current_user
from app.models.User import User

router = APIRouter(
    prefix="/ai_analyses",
    tags=["ai_analyses"]
)

@router.post("/", response_model=AIAnalysisResponse, status_code=status.HTTP_201_CREATED)
def create_ai_analysis(analysis: AIAnalysisCreate, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    client = db.query(Client).filter(Client.id == analysis.client_id).first()
    if not client or client.agency_id != current_user.agency_id:
        raise HTTPException(status_code=403, detail="Not authorized or client not found")

    new_analysis = AIAnalysis(
        client_id=analysis.client_id,
        strategy_summary=analysis.strategy_summary,
        competitor_weakness=analysis.competitor_weakness
    )
    db.add(new_analysis)
    db.commit()
    db.refresh(new_analysis)
    return new_analysis

@router.get("/{client_id}", response_model=list[AIAnalysisResponse])
def get_ai_analyses(client_id: uuid.UUID, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    client = db.query(Client).filter(Client.id == client_id).first()
    if not client or client.agency_id != current_user.agency_id:
        raise HTTPException(status_code=403, detail="Not authorized or client not found")
        
    analyses = db.query(AIAnalysis).filter(AIAnalysis.client_id == client_id).all()
    return analyses
