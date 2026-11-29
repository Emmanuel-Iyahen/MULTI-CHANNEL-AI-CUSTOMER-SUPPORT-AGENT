import os
import asyncio
from telegram import Update
from telegram.ext import ApplicationBuilder, MessageHandler, filters, ContextTypes

from app.schemas import ChatRequest
from app.database import SessionLocal
from app.chat_service import process_chat


def process_telegram_message(sender_id: str, text: str):
    db = SessionLocal()
    try:
        request = ChatRequest(platform="telegram", sender_id=sender_id, message=text)
        return process_chat(request, db)
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):

    if not update.message or not update.message.text:
        return

    sender_id = str(update.message.from_user.id)
    text = update.message.text
    try:
        result = await asyncio.to_thread(process_telegram_message, sender_id, text)
        if result.reply:
            await update.message.reply_text(result.reply)
    except Exception as e:
        print(f"Error processing message: {e}")
        #await update.message.reply_text("An error occurred while processing your message.")



def main():
    token = os.getenv("TELEGRAM_BOT_TOKEN")
    if not token:
        raise ValueError("TELEGRAM_BOT_TOKEN is not set in the environment variables.")

    application = ApplicationBuilder().token(token).build()
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    print("Telegram bot is running...")
    application.run_polling()


if __name__ == "__main__":
    main()