from fastapi import FastAPI

from app.schemas import ChatRequest, ChatResponse
from fastapi import Depends
from sqlalchemy.orm import Session
from app.database import get_db
from app.chat_service import process_chat
from datetime import datetime, timezone
from fastapi import HTTPException
from app.models import Conversation, SupportTicket

app = FastAPI(title = "Multi-channel ai agent")

@app.post("/chat", response_model=ChatResponse)
def chat(request: ChatRequest, db:Session = Depends(get_db)):
    return process_chat(request, db)


@app.get("/tickets")
def get_tickets(db:Session=Depends(get_db)):
    tickets = db.query(SupportTicket).order_by(SupportTicket.id.desc()).all()
    return tickets

@app.post("/conversation/{conversation_id}/resume")
def resume_ai(conversation_id:int, db:Session=Depends(get_db)):
    conversation = db.get(Conversation, conversation_id)
    if conversation is None:
        raise HTTPException(status_code=404, detail="Conversation not found")
    tickets = db.query(SupportTicket).filter(SupportTicket.Conversation_id==conversation_id, SupportTicket.status == "open").all()

    for ticket in tickets:
        ticket.status = "resolved"
        ticket.resolved_at = datetime.now(timezone.utc)

    conversation.mode = "auto"
    db.commit()

    return {
        "message": "AI responses resumed",
        "conversation_id": conversation_id,
        "mode": "auto"
    }