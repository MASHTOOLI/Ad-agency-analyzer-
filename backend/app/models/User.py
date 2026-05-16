import uuid
from sqlalchemy import Column, String, ForeignKey
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship

from app.core.database import Base

class User(Base):
    __tablename__ = "users"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, index=True)

    username = Column(String, unique=True, nullable=False)
    password = Column(String, nullable=False) # This will store the hashed password later!
    email = Column(String, unique=True, index=True, nullable=False)
    role = Column(String, nullable=False, default="member")

    agency_id = Column(UUID(as_uuid=True), ForeignKey("agencies.id"), nullable=False)

    agency = relationship("Agency", back_populates="users")
    client_access = relationship("UserClientAccess", back_populates="user", cascade="all, delete-orphan")