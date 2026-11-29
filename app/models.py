from datetime import datetime, timezone
from sqlalchemy import Column, Integer, String, DateTime, ForeignKey, Text, UniqueConstraint
from sqlalchemy.orm import relationship
from app.database import Base

def utc_now():
    return datetime.now(timezone.utc)

class Customer(Base):
    __tablename__ = "customers"

    id = Column(Integer, primary_key=True)
    platform = Column(String(20), nullable=False)
    sender_id = Column(String(100), nullable=False)
    created_at = Column(DateTime(timezone=True), default=utc_now)
    __table_args__ = (UniqueConstraint("platform", "sender_id", name="uq_platform_sender"),)
    conversations = relationship("Conversation", back_populates="customer")


class Conversation(Base):
    __tablename__ = "conversations"

    id = Column(Integer, primary_key=True)
    customer_id = Column(Integer, ForeignKey("customers.id"), nullable=False)
    mode = Column(String(20), default="auto")
    created_at = Column(DateTime(timezone=True), default=utc_now)
    customer = relationship("Customer", back_populates="conversations")
    messages = relationship("Message", back_populates="conversation")


class Message(Base):
    __tablename__ = "messages"

    id = Column(Integer, primary_key=True)
    conversation_id = Column(Integer, ForeignKey("conversations.id"), nullable=False)
    direction = Column(String(20), nullable=False)  # e.g., "user" or "assistant"
    body = Column(Text, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utc_now)
    conversation = relationship("Conversation", back_populates="messages")


class SupportTicket(Base):
    __tablename__ = "support_tickets"
    id = Column(Integer, primary_key=True)
    Conversation_id = Column(Integer, ForeignKey("conversations.id"), nullable=False)
    question = Column(Text, nullable=False)
    reason = Column(Text)
    status = Column(String(20), default="open")
    created_at = Column(DateTime(timezone=True), default=utc_now)
    resolved_at = Column(DateTime(timezone=True), nullable=True)

    
