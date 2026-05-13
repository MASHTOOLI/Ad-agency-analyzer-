import uuid
from datetime import datetime

from sqlalchemy import Column, String, ForeignKey, DateTime
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship

from app.core.database import Base


class ClientMetric(Base):
    """
    Stores metadata about a Meta Ads CSV/XLSX file uploaded for a specific client.
    The actual file lives in cloud storage; this model holds only the path/URL.
    """
    __tablename__ = "client_metrics"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, index=True)

    # Which client this file belongs to
    client_id = Column(UUID(as_uuid=True), ForeignKey("clients.id", ondelete="CASCADE"), nullable=False)

    # Logical name / label the uploader gave (e.g. "Q1 2025 Meta Ads")
    name = Column(String, nullable=False)

    # Path or URL pointing to the file in cloud storage (e.g. GCS / S3 / Supabase Storage)
    file_path = Column(String, nullable=False)

    # Original file name so callers know what they uploaded
    original_filename = Column(String, nullable=True)

    uploaded_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    # ── relationships ────────────────────────────────────────────────────────────
    client = relationship("Client", back_populates="metrics")
