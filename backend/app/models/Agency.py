import uuid
from sqlalchemy import Column, String
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship

from app.core.database import Base

class Agency(Base):
    __tablename__ = "agencies"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, index=True)
    name = Column(String, nullable=False)
    subscription_plan = Column(String, nullable=False, default="basic")

    # Notice how we just use the string "Client", we do not import the Client class at the top!
    clients = relationship("Client", back_populates="agency")
    users = relationship("User", back_populates="agency")