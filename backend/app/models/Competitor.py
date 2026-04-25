import uuid
from sqlalchemy import Column, String, ForeignKey, JSON, false
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.engine import default
from sqlalchemy.orm import relationship
from app.core.database import Base

class Competitor(Base):
    __tablename__ = "competitors"

    id=Column(UUID(as_uuid=True),primary_key=True, default=uuid.uuid4,index=True)
    client_id=Column(UUID(as_uuid=True), ForeignKey('clients.id'))
    platform_url=Column(String,nullable=False,default="basic")
    platform_type=Column(String,nullable=False,default="basic")
    client = relationship("Client", back_populates="competitors")

