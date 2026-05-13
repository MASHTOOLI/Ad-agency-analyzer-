import uuid
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.models.Competitor import Competitor
from app.models.Client import Client
from app.schemas.pydanticschema import CompetitorCreate, CompetitorResponse
from app.api.deps import get_current_user
from app.models.User import User

router = APIRouter(
    prefix="/competitors",
    tags=["competitors"]
)

@router.post("/", response_model=CompetitorResponse, status_code=status.HTTP_201_CREATED)
def create_competitor(competitor: CompetitorCreate, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    client = db.query(Client).filter(Client.id == competitor.client_id).first()
    if not client or client.agency_id != current_user.agency_id:
        raise HTTPException(status_code=403, detail="Not authorized or client not found")

    new_competitor = Competitor(
        client_id=competitor.client_id,
        platform_url=competitor.platform_url,
        platform_type=competitor.platform_type
    )
    db.add(new_competitor)
    db.commit()
    db.refresh(new_competitor)
    return new_competitor

from app.models.AIAnalysis import AIAnalysis
from app.services.scraper_service import service as scraper_service
from app.services.ai_service import service as ai_service
from typing import Dict, Any

@router.get("/{client_id}", response_model=list[CompetitorResponse])
def list_competitors(client_id: uuid.UUID, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    client = db.query(Client).filter(Client.id == client_id).first()
    if not client or client.agency_id != current_user.agency_id:
        raise HTTPException(status_code=403, detail="Not authorized or client not found")
        
    competitors = db.query(Competitor).filter(Competitor.client_id == client_id).all()
    return competitors


@router.post("/analyze", response_model=Dict[str, Any])
async def analyze_competitor(competitor: CompetitorCreate, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    client = db.query(Client).filter(Client.id == competitor.client_id).first()
    if not client or client.agency_id != current_user.agency_id:
        raise HTTPException(status_code=403, detail="Not authorized or client not found")

    brand_name = competitor.platform_url.rstrip("/").split("/")[-1] or "competitor"
    
    # 1. Scrape real data
    scraped_ads = await scraper_service.scrape_ads(competitor.platform_url, limit=15)
    if not scraped_ads:
        raise HTTPException(status_code=400, detail="No ads were found for this competitor on Meta Ad Library. Analysis aborted.")
    
    # 2. Analyze with Gemini
    ai_result = ai_service.analyze_ads(brand_name, scraped_ads)
    if not ai_result:
        raise HTTPException(status_code=500, detail="Failed to generate AI analysis from the data.")
        
    # 3. Save Competitor URL
    new_competitor = Competitor(
        client_id=competitor.client_id,
        platform_url=competitor.platform_url,
        platform_type=competitor.platform_type
    )
    db.add(new_competitor)
    
    # 4. Save AI Analysis
    weaknesses_text = "\n".join(
        f"• {w['title']}: {w['desc']}" for w in ai_result.get("weaknesses", [])
    )
    
    new_analysis = AIAnalysis(
        client_id=competitor.client_id,
        strategy_summary={},  # Metrics removed
        competitor_weakness=weaknesses_text
    )
    db.add(new_analysis)
    
    db.commit()
    
    return {
        "url": competitor.platform_url,
        "brand": brand_name,
        "weaknesses": ai_result.get("weaknesses", []),
        "pitch": ai_result.get("pitch", ""),
        "raw_ads": scraped_ads
    }

