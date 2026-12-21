"""Create local sandbox credentials exactly once, without printing secrets."""

import os
import secrets
from pathlib import Path

import httpx
from cryptography.fernet import Fernet

path = Path(".env")
if path.exists():
    raise SystemExit("Existing .env preserved")
base = os.getenv("TMS_BASE_URL", "https://d2fx6o52qv8n2b.cloudfront.net")
response = httpx.post(
    base + "/v1/sandbox/tenants", json={"name": "rescue-demo"}, timeout=30
)
response.raise_for_status()
key = response.json()["api_key"]
with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w") as f:
    for name, value in dict(
        TMS_BASE_URL=base,
        TMS_API_KEY=key,
        APP_KEY=Fernet.generate_key().decode(),
        OPS_PASSWORD=secrets.token_hex(18),
        WEBHOOK_SECRET=secrets.token_hex(24),
        ENABLE_EVAL_HOOKS="true",
        OUTREACH_LIMIT="10",
        REMINDER_MINUTES="30",
    ).items():
        print(name + "=" + value, file=f)
print("Created .env. Find the desk password in OPS_PASSWORD.")
