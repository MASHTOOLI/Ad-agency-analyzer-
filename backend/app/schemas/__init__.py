from pydantic import BaseModel, EmailStr, HttpUrl, Field
from typing import List, Optional
from uuid import UUID

class AgencyBase(BaseModel):
    name: str
    subscription:str

class AgencyCreate(AgencyBase):
    api_key_plain:str

class AgencyResponse(AgencyBase):
    id: UUID
    api_key_plain:str
    class Config:
        from_attributes=True

class UserBase(BaseModel):
    email: EmailStr
    role:str
    its_super_Admin:bool

class UserCreate(UserBase):
    agency_id:UUID

class UserResponse(UserBase):
    id:UUID
    agency_id:UUID
    class Config:
        from_attributes=True

class ClientBase(BaseModel):
    name: str
    domain_url:str

class ClientCreate(ClientBase):
    agency_id:UUID

class ClientResponse(ClientBase):
    id:UUID
    agency_id:UUID
    class Config:
        from_attributes=True

class UserClientAccessBase(BaseModel):
    client_id:UUID
class UserClientAccessCreate(UserClientAccessBase):
    client_id:UUID

class UserClientAccessResponse(UserClientAccessBase):
    id:UUID
    client_id:UUID



class AIAnalysisBase(BaseModel):
    strategy_summary:dict
    competitor_weakness:str

class AIAnalysisCreate(AIAnalysisBase):
    client_id:UUID

class AIAnalysisResponse(AIAnalysisBase):
    id:UUID
    client_id:UUID
    class Config:
        from_attributes=True

class CampaignBase(BaseModel):
    source_file_url:str
    campaign_name:str
    total_spend:float
    cost_per_result:float

class CampaignCreate(CampaignBase):
    client_id:UUID

class CampaignResponse(CampaignBase):
    id:UUID
    client_id:UUID
    class Config:
        from_attributes=True

class CompetitorBase(BaseModel):
    page_url:str

class CompetitorCreate(CompetitorBase):
    competitor_id:UUID

class CompetitorResponse(CompetitorBase):
    id:UUID
    competitor_id:UUID
    class Config:
        from_attributes=True

class Ad_ArchiveBase(BaseModel):
    ad_text:str
    media_url:str

class Ad_ArchiveCreate(Ad_ArchiveBase):
    competitor_id:UUID
class Ad_ArchiveResponse(Ad_ArchiveBase):
    id:UUID
    competitor_id:UUID

class Post_ArchiveBase(BaseModel):
    post_text: str

class Post_ArchiveCreate(Post_ArchiveBase):
    competitor_id: UUID

class Post_ArchiveResponse(Post_ArchiveBase):
    id: UUID
    competitor_id: UUID

    class Config:
        from_attributes = True




