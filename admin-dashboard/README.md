# Admin dashboard

This is a dependency-free dashboard for the existing support API. It uses:

- `GET /tickets` to display escalations. The local dashboard server enriches this response with the customer channel using a read-only database lookup.
- `POST /conversation/{conversation_id}/resume` to resolve open tickets and resume AI replies.
- A read-only `/admin/conversations` dashboard route displays recent customer enquiries and AI responses from the existing models.

## Run locally

Start FastAPI on port 8000, then run the included dashboard server from the project root:

```bash
python3 admin-dashboard/serve.py
```

Open <http://127.0.0.1:3000>. The server proxies only the dashboard's two API routes, so it works without changing the existing FastAPI application or enabling CORS.

If the API uses another address, pass it explicitly:

```bash
python3 admin-dashboard/serve.py --api-url http://127.0.0.1:8080
```

For production, serve this directory at an admin route through the same host or reverse proxy as the API. No dashboard configuration is required in that setup.
