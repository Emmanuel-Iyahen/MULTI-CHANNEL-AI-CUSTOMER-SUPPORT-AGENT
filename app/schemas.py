from typing import Literal
from pydantic import BaseModel, Field


class ChatRequest(BaseModel):
    platform: Literal["web", "whatsapp", "telegram"] 
    sender_id: str = Field(min_length=1, max_length=100, description="The ID of the sender")
    message: str = Field(min_length=1)



class ChatResponse(BaseModel):
    customer_id: int
    conversation_id: int
    message_id: int
    reply: str | None



class AgentDecision(BaseModel):
    action: Literal["answer", "escalate"]
    reply: str
    reason: str