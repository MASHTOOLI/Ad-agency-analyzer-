import uuid
from pydantic import BaseModel, EmailStr, HttpUrl, Field, ConfigDict
from typing import List, Optional
from uuid import UUID

class AgencyBase(BaseModel):
    name: str
    subscription:str

class AgencyCreate(AgencyBase):
    pass


class AgencyResponse(AgencyBase):
    id: UUID
    api_key_plain:str
    model_config = ConfigDict(from_attributes=True)

class UserBase(BaseModel):
    email: EmailStr
    role:str


class UserCreate(UserBase):
    agency_id:UUID
    username:str

    password:str=Field(min_length=8,pattern=r"[@$!%*?&].*",
                       description="Password must be at least 8 characters and contain a special character"
    )


class UserPublic(BaseModel):
    id: UUID
    username:str


class UserPrivate(UserPublic):
    email:EmailStr


class Token(BaseModel):
    access_token:str
    token_type:str


class UserResponse(UserBase):
    id:UUID

    agency_id:UUID
    model_config = ConfigDict(from_attributes=True)

class ClientBase(BaseModel):
    name: str
    domain_url:str

class ClientCreate(ClientBase):
    agency_id:UUID

class ClientResponse(ClientBase):
    id:UUID

    agency_id:UUID
    model_config = ConfigDict(from_attributes=True)


class UserClientAccessBase(BaseModel):
    client_id:UUID
    user_id:UUID
class UserClientAccessCreate(UserClientAccessBase):
    pass

class UserClientAccessResponse(UserClientAccessBase):
    id:UUID
    client_id:UUID
    user_id:UUID



class AIAnalysisBase(BaseModel):
    strategy_summary:dict
    competitor_weakness:str

class AIAnalysisCreate(AIAnalysisBase):
    client_id:UUID

class AIAnalysisResponse(AIAnalysisBase):
    id:UUID
    client_id:UUID
    model_config = ConfigDict(from_attributes=True)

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
    model_config = ConfigDict(from_attributes=True)

class CompetitorBase(BaseModel):
    page_url:str

class CompetitorCreate(CompetitorBase):
    competitor_id:UUID

class CompetitorResponse(CompetitorBase):
    id:UUID
    competitor_id:UUID
    model_config = ConfigDict(from_attributes=True)
