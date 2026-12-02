from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class WaConversation(Base):
    __tablename__ = "wa_conversations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    wa_id: Mapped[str] = mapped_column(String(32), unique=True, index=True)
    phone: Mapped[str] = mapped_column(String(32))
    profile_name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    customer_id: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)  # sans FK : le dataset peut être réimporté
    state: Mapped[str] = mapped_column(String(12), default="form")   # form | active
    form_step: Mapped[int] = mapped_column(Integer, default=0)
    form_data: Mapped[dict] = mapped_column(JSONB, default=dict)
    pending_order: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    last_products: Mapped[list | None] = mapped_column(JSONB, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    last_message_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), index=True)


class WaMessage(Base):
    __tablename__ = "wa_messages"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    conversation_id: Mapped[int] = mapped_column(
        ForeignKey("wa_conversations.id", ondelete="CASCADE"), index=True
    )
    direction: Mapped[str] = mapped_column(String(3))     # in | out
    sender: Mapped[str] = mapped_column(String(10))       # customer | ai | agent
    body: Mapped[str] = mapped_column(Text)
    wa_message_id: Mapped[str | None] = mapped_column(String(120), unique=True, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())