from app.models import Customer, Conversation, Message, SupportTicket
from app.schemas import ChatRequest, ChatResponse
from sqlalchemy.orm import Session
from app.agent import generate_ai_response

def process_chat(request: ChatRequest, db: Session) -> ChatResponse:
    customer = db.query(Customer).filter(Customer.platform == request.platform, Customer.sender_id == request.sender_id).first()

    if customer is None:
        customer = Customer(platform=request.platform, sender_id=request.sender_id)
        db.add(customer)
        db.flush()  # Flush to get the customer.id for the conversation

    conversation = db.query(Conversation).filter(Conversation.customer_id == customer.id).order_by(Conversation.id.desc()).first()

    if conversation is None:
        conversation = Conversation(customer_id=customer.id, mode="auto")
        db.add(conversation)
        db.flush()  # Flush to get the conversation.id for the message


    previous_messages = db.query(Message).filter(Message.conversation_id == conversation.id).order_by(Message.id.desc()).limit(10).all()

    previous_messages.reverse()

    conversation_history = [
        {
            "direction": message.direction,
            "body": message.body
        }

        for message in previous_messages
    ]


    incoming = Message(conversation_id=conversation.id, direction="inbound", body=request.message)
    db.add(incoming)
    db.flush()  # Flush to get the incoming.id for the reply

    if conversation.mode == "human":
        db.commit()

        return ChatResponse(
            customer_id = customer.id,
            conversation_id=conversation.id,
            message_id=incoming.id,
            reply=None
        )

    decision = generate_ai_response(
        customer_message=request.message,
        conversation_history=conversation_history
    )

    if decision.action == "escalate":
        ticket = SupportTicket(
            Conversation_id = conversation.id,
            question = request.message,
            reason=decision.reason,
            status="open"
        )
        db.add(ticket)
        conversation.mode = "human"
        reply = "I'll forward your request to our support team to assist you further"
    else:
        reply = decision.reply


    outgoing = Message(conversation_id=conversation.id, direction="outbound", body=reply)
    db.add(outgoing)
    db.commit()

    return ChatResponse(
        customer_id=customer.id,
        conversation_id=conversation.id,
        message_id=outgoing.id,
        reply=reply
    )

