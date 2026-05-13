import uuid
from pydantic import BaseModel, EmailStr, HttpUrl, Field, ConfigDict
from typing import List, Optional
from uuid import UUID

class AgencyBase(BaseModel):
    name: str
    subscription: str   # what callers send / receive

class AgencyCreate(AgencyBase):
    pass


class AgencyResponse(BaseModel):
    id: UUID
    name: str
    # The DB column is subscription_plan; expose it as subscription in the API
    subscription: str = Field(alias="subscription_plan")
    model_config = ConfigDict(from_attributes=True, populate_by_name=True)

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
    email: EmailStr
    role: str
    agency_id: UUID
    model_config = ConfigDict(from_attributes=True)


class UserMemberResponse(BaseModel):
    """Used when listing all members of an agency."""
    id: UUID
    username: str
    email: EmailStr
    role: str
    is_agency_owner: bool = False
    model_config = ConfigDict(from_attributes=True)


class UserRoleUpdate(BaseModel):
    """Body for PATCH /users/{user_id}/role"""
    role: str


class UserInvite(BaseModel):
    email: EmailStr
    username: str
    password: str = Field(min_length=8, pattern=r"[@$!%*?&].*")
    role: str


class Token(BaseModel):
    access_token:str
    token_type:str


class UserResponse(UserBase):
    id:UUID

    agency_id:UUID
    model_config = ConfigDict(from_attributes=True)

class ClientBase(BaseModel):
    name: str
    industry: Optional[str] = None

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
    platform_url:str
    platform_type:str

class CompetitorCreate(CompetitorBase):
    client_id:UUID

class CompetitorResponse(CompetitorBase):
    id:UUID
    client_id:UUID
    model_config = ConfigDict(from_attributes=True)


# ── Client Metrics (CSV / XLSX uploads) ──────────────────────────────────────

class ClientMetricBase(BaseModel):
    name: str
    original_filename: Optional[str] = None

class ClientMetricCreate(ClientMetricBase):
    client_id: UUID

class ClientMetricResponse(ClientMetricBase):
    id: UUID
    client_id: UUID
    file_path: str
    uploaded_at: str          # ISO-8601 string

    model_config = ConfigDict(from_attributes=True)


# ── Dashboard query payloads ──────────────────────────────────────────────────

class CubeQuery(BaseModel):
    """Body for POST /metrics/{metric_id}/query/cube"""
    dimensions: List[str]
    metric: str

class TrendQuery(BaseModel):
    """
    Body for POST /metrics/{metric_id}/query/trends.

    - **metric**     : the numeric column to aggregate (required)
    - **date_col**   : override the auto-detected date column (optional)
    - **dimensions** : one or more dimension columns to break the trend down by
                       e.g. ["Campaign name"] → spend per campaign per month
                       leave empty for a simple total-per-month trend
    """
    metric: str
    date_col: Optional[str] = None
    dimensions: Optional[List[str]] = None
