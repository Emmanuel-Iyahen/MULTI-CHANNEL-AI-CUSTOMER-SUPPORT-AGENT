"""Serve the admin dashboard and proxy its two API routes.

Run from any directory with: python3 admin-dashboard/serve.py
"""

from __future__ import annotations

import argparse
import json
import mimetypes
import os
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen


STATIC_ROOT = Path(__file__).resolve().parent
PROJECT_ROOT = STATIC_ROOT.parent
DEFAULT_API_URL = "http://127.0.0.1:8000"


class DashboardHandler(BaseHTTPRequestHandler):
    api_url = DEFAULT_API_URL

    def do_GET(self) -> None:
        path = urlsplit(self.path).path
        if path == "/admin/tickets":
            self._serve_enriched_tickets()
            return
        if path == "/admin/conversations":
            self._serve_conversations()
            return
        if path == "/tickets":
            self._proxy("GET", path)
            return
        self._serve_static(path)

    def do_POST(self) -> None:
        path = urlsplit(self.path).path
        parts = path.strip("/").split("/")
        if len(parts) == 3 and parts[0] == "conversation" and parts[2] == "resume" and parts[1].isdigit():
            self._proxy("POST", path)
            return
        self._json_error(404, "Not found")

    def _proxy(self, method: str, path: str) -> None:
        request = Request(
            f"{self.api_url}{path}",
            method=method,
            headers={"Accept": "application/json"},
        )
        try:
            with urlopen(request, timeout=10) as response:
                body = response.read()
                self.send_response(response.status)
                self.send_header("Content-Type", response.headers.get("Content-Type", "application/json"))
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
        except HTTPError as error:
            body = error.read()
            self.send_response(error.code)
            self.send_header("Content-Type", error.headers.get("Content-Type", "application/json"))
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        except (URLError, TimeoutError) as error:
            reason = getattr(error, "reason", str(error))
            self._json_error(502, f"Could not reach the support API at {self.api_url}: {reason}")

    def _serve_enriched_tickets(self) -> None:
        """Use the existing tickets API, then add channel data read-only."""
        try:
            with urlopen(f"{self.api_url}/tickets", timeout=10) as response:
                tickets = json.loads(response.read())
        except HTTPError as error:
            self._json_error(error.code, "The support API could not return tickets")
            return
        except (URLError, TimeoutError, json.JSONDecodeError) as error:
            reason = getattr(error, "reason", str(error))
            self._json_error(502, f"Could not reach the support API at {self.api_url}: {reason}")
            return

        try:
            if str(PROJECT_ROOT) not in sys.path:
                sys.path.insert(0, str(PROJECT_ROOT))
            from app.database import SessionLocal
            from app.models import Conversation, Customer

            conversation_ids = {
                ticket.get("Conversation_id", ticket.get("conversation_id"))
                for ticket in tickets
            }
            conversation_ids.discard(None)
            with SessionLocal() as database:
                rows = (
                    database.query(Conversation.id, Customer.platform)
                    .join(Customer, Conversation.customer_id == Customer.id)
                    .filter(Conversation.id.in_(conversation_ids))
                    .all()
                )
                channels = {conversation_id: platform for conversation_id, platform in rows}
            for ticket in tickets:
                conversation_id = ticket.get("Conversation_id", ticket.get("conversation_id"))
                ticket["platform"] = channels.get(conversation_id, "unknown")
        except Exception as error:
            # Tickets remain usable if optional channel enrichment is unavailable.
            print(f"Channel enrichment unavailable: {error}")
            for ticket in tickets:
                ticket["platform"] = "unknown"

        body = json.dumps(tickets).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _serve_conversations(self) -> None:
        """Return recent conversation threads for the read-only admin view."""
        try:
            if str(PROJECT_ROOT) not in sys.path:
                sys.path.insert(0, str(PROJECT_ROOT))
            from app.database import SessionLocal
            from app.models import Conversation, Customer, Message

            with SessionLocal() as database:
                conversations = (
                    database.query(Conversation, Customer)
                    .join(Customer, Conversation.customer_id == Customer.id)
                    .order_by(Conversation.id.desc())
                    .all()
                )
                conversation_ids = [conversation.id for conversation, _ in conversations]
                messages = (
                    database.query(Message)
                    .filter(Message.conversation_id.in_(conversation_ids))
                    .order_by(Message.conversation_id.desc(), Message.id.asc())
                    .all()
                    if conversation_ids
                    else []
                )

                messages_by_conversation = {conversation_id: [] for conversation_id in conversation_ids}
                for message in messages:
                    messages_by_conversation[message.conversation_id].append({
                        "id": message.id,
                        "direction": message.direction,
                        "body": message.body,
                        "created_at": message.created_at.isoformat() if message.created_at else None,
                    })

                result = [{
                    "id": conversation.id,
                    "mode": conversation.mode,
                    "created_at": conversation.created_at.isoformat() if conversation.created_at else None,
                    "customer": {
                        "id": customer.id,
                        "sender_id": customer.sender_id,
                        "platform": customer.platform,
                    },
                    "messages": messages_by_conversation.get(conversation.id, []),
                } for conversation, customer in conversations]
        except Exception as error:
            self._json_error(500, f"Could not load conversations: {error}")
            return

        body = json.dumps(result).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _serve_static(self, request_path: str) -> None:
        relative_path = "index.html" if request_path in ("", "/") else request_path.lstrip("/")
        file_path = (STATIC_ROOT / relative_path).resolve()

        if STATIC_ROOT not in file_path.parents or not file_path.is_file():
            self._json_error(404, "Not found")
            return

        body = file_path.read_bytes()
        content_type, _ = mimetypes.guess_type(file_path.name)
        self.send_response(200)
        self.send_header("Content-Type", f"{content_type or 'application/octet-stream'}; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        self.wfile.write(body)

    def _json_error(self, status: int, detail: str) -> None:
        body = json.dumps({"detail": detail}).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def main() -> None:
    parser = argparse.ArgumentParser(description="Serve the support admin dashboard")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", default=3000, type=int)
    parser.add_argument("--api-url", default=os.environ.get("ADMIN_API_URL", DEFAULT_API_URL))
    args = parser.parse_args()

    DashboardHandler.api_url = args.api_url.rstrip("/")
    server = ThreadingHTTPServer((args.host, args.port), DashboardHandler)
    print(f"Dashboard: http://{args.host}:{args.port}")
    print(f"API proxy: {DashboardHandler.api_url}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
