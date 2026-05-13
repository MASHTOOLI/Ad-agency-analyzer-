import uuid
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.models.Agency import Agency
from app.schemas.pydanticschema import AgencyCreate, AgencyResponse

router = APIRouter(
    prefix="/agencies",
    tags=["agencies"]
)

@router.post("/", response_model=AgencyResponse, status_code=status.HTTP_201_CREATED)
def create_agency(agency: AgencyCreate, db: Session = Depends(get_db)):
    new_agency = Agency(
        name=agency.name,
        subscription_plan=agency.subscription
    )
    db.add(new_agency)
    db.commit()
    db.refresh(new_agency)
    return new_agency

@router.get("/", response_model=list[AgencyResponse])
def list_agencies(skip: int = 0, limit: int = 100, db: Session = Depends(get_db)):
    agencies = db.query(Agency).offset(skip).limit(limit).all()
    return agencies

@router.get("/{agency_id}", response_model=AgencyResponse)
def get_agency(agency_id: uuid.UUID, db: Session = Depends(get_db)):
    agency = db.query(Agency).filter(Agency.id == agency_id).first()
    if not agency:
        raise HTTPException(status_code=404, detail="Agency not found")
    return agency
