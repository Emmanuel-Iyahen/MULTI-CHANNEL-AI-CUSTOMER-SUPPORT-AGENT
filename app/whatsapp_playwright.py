
import os
import logging
from pathlib import Path
from dotenv import load_dotenv
from playwright.sync_api import sync_playwright

from app.database import SessionLocal
from app.schemas import ChatRequest
from app.chat_service import process_chat

# # Find the .env file in the project root
BASE_DIR = Path(__file__).resolve().parent.parent



# Load environment variables from the project .env file.
load_dotenv(BASE_DIR / ".env")


SESSION_DIR = BASE_DIR / ".whatsapp_session"

POLL_INTERVAL = 2000

SENDER_ID = os.getenv("WHATSAPP_TEST_SENDER_ID")

MESSAGE_SELECTOR = "[data-testid='msg-container']"
COMPOSER_SELECTOR = "#main footer [contenteditable='true']"

ALIGNMENT_THRESHOLD = 40


# Configure application logging.
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s"
)

logger = logging.getLogger(__name__)



def process_whatsapp_message(sender_id: str, text: str):
    db = SessionLocal()
    try:
        request = ChatRequest(platform="whatsapp", sender_id=sender_id, message=text)
        result = process_chat(request, db)
        return result
    except Exception:
        db.rollback()
        logger.exception("Error processing WhatsApp message")
        raise
    finally:
        db.close()



def get_message_id(message):

    container = message.locator("xpath=ancestor-or-self::*[@data-id][1]")

    if container.count() == 0:
        return None

    return container.get_attribute("data-id")


def get_message_text(message):

    text_element = message.locator(".selectable-text")

    if text_element.count() == 0:
        return None

    text = text_element.first.inner_text().strip()

    return text if text else None


def get_message_direction(message, chat):

    message_box = message.bounding_box()

    chat_box = chat.bounding_box()

    if not message_box or not chat_box:
        return None

    message_left = message_box["x"] - chat_box["x"]

    message_right = message_box["x"] + message_box["width"] - chat_box["x"]

    chat_width = chat_box["width"]

    left_distance = message_left

    right_distance = chat_width - message_right

    if abs(left_distance - right_distance) < ALIGNMENT_THRESHOLD:
        return None

    if left_distance < right_distance:
        return "incoming"

    return "outgoing"


def get_messages(chat):

    message_elements = chat.locator(MESSAGE_SELECTOR)

    messages = []

    for index in range(message_elements.count()):

        message = message_elements.nth(index)

        message_id =  get_message_id(message)

        message_text = get_message_text(message)

        if not message_id or not message_text:
            continue

        direction = get_message_direction(message, chat)

        messages.append({"id": message_id, "text": message_text, "direction": direction})

    return messages


def send_whatsapp_message(page, text: str):

    composer = page.locator(COMPOSER_SELECTOR).first

    composer.wait_for(state="visible", timeout=1000)

    composer.click()

    composer.fill(text)

    composer.press("Enter")

    logger.info("AI reply Submtted to WhatsApp")



def monitor_whatsapp(page, chat):

    existing_messages = get_messages(chat)

    processed_ids = {message["id"] for message in existing_messages}

    ai_sent_messages = set()

    logger.info("Monitoring WhatsApp messages...", len(processed_ids))

    print("whatsapp agent is running...")

    print("Listening for new messages")

    print("Press Ctrl+C to stop the agent")


    while True:
        try:
            messages = get_messages(chat)

            for message in messages:
                message_id = message["id"]
                message_text = message["text"]
                direction = message["direction"]

                if message_id in processed_ids:
                    continue

                if message_text in ai_sent_messages:
                    processed_ids.add(message_id)
                    logger.info("Skipping AI-sent message: %s", message_text)
                    continue

                if direction is None:
                    processed_ids.add(message_id)
                    logger.warning("Skipping message with unknown direction: %s", message_text)
                    continue

                if direction == "outgoing":
                    processed_ids.add(message_id)
                    logger.info("Skipping outgoing message: %s", message_text)
                    continue

                if direction != "incoming":
                    continue

                processed_ids.add(message_id)

                logger.info("New incoming message detected: %s", message_text)


                result = process_whatsapp_message(sender_id=SENDER_ID, text=message_text)

                if result.reply is None:
                    logger.info("No reply generated for message: %s", message_text)
                    continue

                ai_sent_messages.add(result.reply.strip())


                send_whatsapp_message(page, result.reply)

                logger.info("AI reply sent to WhatsApp: %s", result.reply)

            page.wait_for_timeout(POLL_INTERVAL)

        except KeyboardInterrupt:
            logger.info("Stopping WhatsApp monitoring...")

            page.wait_for_timeout(3000)



def main():
    with sync_playwright() as playwright:
        context = playwright.chromium.launch_persistent_context(
            user_data_dir=str(SESSION_DIR),
            headless=False
        )
        try:
            page = (context.pages[0] if context.pages else context.new_page())
            page.goto(
                "https://web.whatsapp.com",
                wait_until="domcontentloaded",
                timeout=6000
            )

            logger.info("whatsapp web opened")

            page.locator('#side').wait_for(
                state="visible",
                timeout=9000
            )

            logger.info("whatsapp chat interface loaded")

            input("Open your test customer conversation")

            chat = page.locator("#main")

            chat.wait_for(state="visible", timeout=3000)

            monitor_whatsapp(
                page,
                chat
            )

        except KeyboardInterrupt:
            logger.info("whatsapp AI agent stopped")

        finally:
            context.close()


if __name__ == "__main__":
    main()




