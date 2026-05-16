import uuid
from sqlalchemy import Column, String, ForeignKey
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship
from app.core.database import Base



class Client(Base):
    __tablename__ = "clients"


    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, index=True)
    agency_id = Column(UUID(as_uuid=True), ForeignKey("agencies.id"), nullable=False)

    name = Column(String, nullable=False)

    industry = Column(String, nullable=True)

    agency = relationship("Agency", back_populates="clients")
    competitors = relationship("Competitor", back_populates="client")
    user_access = relationship("UserClientAccess", back_populates="client", cascade="all, delete-orphan")
    ai_analyses = relationship("AIAnalysis", back_populates="client")
    metrics = relationship("ClientMetric", back_populates="client", cascade="all, delete-orphan")