from datetime import datetime
from typing import Any

from sqlalchemy import JSON, Boolean, DateTime, ForeignKey, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from relationship_manager.db.base import Base


class Call(Base):
    __tablename__ = "calls"

    id: Mapped[int] = mapped_column(primary_key=True)
    provider_call_id: Mapped[str | None] = mapped_column(String(128), unique=True, index=True)
    investor_id: Mapped[int | None] = mapped_column(ForeignKey("investors.id"), index=True)
    direction: Mapped[str] = mapped_column(String(16), default="inbound", nullable=False)
    state: Mapped[str] = mapped_column(String(32), default="started", nullable=False, index=True)
    language: Mapped[str | None] = mapped_column(String(8))
    current_step: Mapped[str] = mapped_column(
        String(64), default="awaiting_language", nullable=False, index=True
    )
    collected_data: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    escalation_detected: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    summary: Mapped[str | None] = mapped_column(Text)
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )

    investor = relationship("Investor", back_populates="calls")
    tickets = relationship("Ticket", back_populates="call")
