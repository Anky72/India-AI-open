# Dellivery NDR Rescue

A one-service hackathon pilot for helping customers after failed deliveries. The desk creates a private customer chat. Rules collect a proposed correction, obtain confirmation and update the TMS. The dashboard distinguishes a recovery action from delivery.

[Live Railway demo](https://india-ai-open-production.up.railway.app/) · [Health check](https://india-ai-open-production.up.railway.app/health)

Use synthetic shipments only. Rules handle explicit instructions. For unclear requests the live service can use Gemini 3.1 Flash-Lite to propose an action. The customer must confirm shipment changes. An explicit messaging opt-out applies immediately.

## Run the demo

Use Python 3.12 and Node 22 or 24. Start in this project directory. Keep the private pack outside Git. The setup command creates a new sandbox tenant and writes a local .env once. Read OPS_PASSWORD there to sign in. Do not share that file.

```sh
python -m venv .venv
# Linux/macOS
source .venv/bin/activate
# Windows PowerShell instead runs .venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python setup_demo.py
cd web
npm ci
npx vite build
cd ..
python -m alembic upgrade head
python -m uvicorn app.main:app --env-file .env --no-access-log
```

Open http://localhost:8000 and sign in. Choose Demo chat, select a reason and language, then Create sandbox NDR. Click Customer chat to open a second tab. The fragment is a private bearer token. Test “tomorrow evening”, review the exact date and say “yes”. On Saturday choose an offered weekday. Return to Timeline to see the write. STOP is persistent across cases with the same sandbox key and phone. Test it last.

Alternatively run `docker compose up --build` after creating .env. Compose uses a SQLite volume. The Docker entrypoint runs migrations. For native PostgreSQL export DATABASE_URL before running Alembic and Uvicorn.

## Architecture

```mermaid
flowchart TD
  P[Ten-minute poll] --> I[Deduplicate tenant and NDR]
  H[Webhook notification] --> P
  I --> F[Conversation state]
  F <--> C[Private web chat]
  F -->|Unclear and safe| G[Optional Gemini classifier]
  G -->|Draft only| F
  F -->|Silence| M[One reminder]
  M -->|Demo only| S[Browser call simulation]
  M -->|Unanswered| U
  S -->|Keypad| F
  F --> D[Commit confirmed intent]
  D --> T[TMS write]
  T -->|Uncertain| R[Read timeline]
  R -->|Missing| O[Retry same key]
  O --> T
  T -->|Confirmed| A[Case history]
  R -->|Matched| A
  F --> A
  A --> U[Ops desk]
  U -->|Takeover| F
```

One worker only. Shipment and contact locks, scheduler and rolling rate budget are process-local. Background requests get at most 24 of 30 slots per minute. A full 2,000-event sweep takes 40 pages before retries. The ten-minute schedule targets first contact within 30 minutes on an always-on worker. This is a design target. Automatic chat creation does not guarantee a customer received a notification.

## Configuration

|Variable|Meaning|
|---|---|
|APP_KEY|Stable Fernet key. Back it up securely. Replacing it strands pending work.|
|OPS_PASSWORD|High-entropy desk password held in browser memory during a session.|
|TMS_API_KEY|Default tenant for polling and demo creation. Eval keys are supplied per request and encrypted at rest.|
|TMS_BASE_URL|https://d2fx6o52qv8n2b.cloudfront.net per task. Pack README names d1koyi9gmfyw6w.cloudfront.net. See docs/tms_notes.md.|
|DATABASE_URL|Defaults to sqlite:///pilot.db. PostgreSQL uses psycopg.|
|JOBS, OUTREACH_LIMIT|Jobs default true. Automatic case cap defaults to 10 per tenant. Use 0 for unlimited. Remove cap only for an approved rollout.|
|REMINDER_MINUTES|30 by default. One reminder after this delay, desk after another interval. The worker checks its local timer every 30 seconds.|
|WEBHOOK_SECRET|Optional random secret. Register the HTTPS URL ending in /api/webhooks/{secret} via POST /v1/webhooks with a JSON url field and tenant bearer auth. Notifications trigger a fresh open-feed poll. Keep URLs out of logs.|
|ENABLE_EVAL_HOOKS|Only literal true enables the grader routes. Enabled for this pilot. Disable outside grading.|
|GEMINI_API_KEY|Optional Gemini 3.1 Flash-Lite classification of unclear messages. Missing key, exhausted quota or invalid output falls back to clarification and ops.|
|INPUT_INR_PER_M, OUTPUT_INR_PER_M, MESSAGE_INR|INR per million input or output tokens and per outbound message. Unpriced spend shows a dash. No vendor rates assumed.|
|APP_URL|Smoke tests default to http://localhost:8000. Set to your trusted deployed origin to repeat there.|

In Demo chat select **Mango Demo** for a warm greeting, English, Hindi or Hinglish and all actions. **Lotus Demo** uses a neutral greeting, Tamil or English and routes prepaid requests to ops. Compare the COD opener and try “pay online” in each. Choose TMS brand for the unmodified shipment. The desk shows the active policy.

Edit brands.json for language lists, warm or neutral greetings, permitted actions and team contact. Restart for new cases. STOP always takes priority. Set a real desk contact before rollout.

## Conversations and privacy

Every eval start creates an independent draft and timeline. Automatic polling still deduplicates by tenant and NDR. Contact opt-outs apply across sessions. Each replay stores the original NDR in its case data for write matching. A repeat of the last successful payload for that shipment, NDR and action reuses the result. A newer correction advances the revision. Conflicting pending requests go to ops.

An explicit messaging opt-out takes effect immediately. Ambiguous stop requests and conflicting actions ask for clarification. A date correction retains an existing slot and prompts for confirmation again.

Use synthetic demo data only. Google may review free-tier inputs and outputs. Use an unbilled Google AI Studio project and set GEMINI_API_KEY in private service variables to classify unclear messages. Without it the service uses rules and escalates unresolved messages. The classifier receives only the redacted current message, with known shipment tokens removed using salted fingerprints. The filter drops likely identity and address clauses and strips phone numbers. A conservative delivery vocabulary gates the remaining text. Unknown terms or suspicious recipient cues route to ops when classification is enabled. Expect extra escalations. Names that coincide with ordinary words remain a risk. Validate on representative private data before enabling external inference outside the pilot. The model cannot confirm, opt out, or write directly.

## Tests and scores

Run `python -m pytest -q tests/test_rubric.py -k "test_rubric["` for the 100-message set in eval/rubric.tsv. Each language covers five messages for each of the five reasons. The rules-only baseline was English 12, Hindi 16, Hinglish 17 and Tamil 15 out of 25 each. After tuning all four score 25/25. This measures the expected next state or confirmed action and selected fields on fixed examples. It is not a blind estimate of live accuracy. The test clock is 24 December 2026. See [the earlier regression report](docs/regression.md) for a separate historical run.

```sh
python -m pytest -q
python eval/run.py --errors
python smoke.py
# Optional browser test
python -m pip install playwright
python -m playwright install chromium
python smoke_ui.py
```

The smoke tests need a running service. They create sandbox shipments and the first schedules a real sandbox re-attempt. Run on an isolated tenant. The UI test needs an English browser and an uncrowded demo desk. CHROMIUM_PATH can select a local executable. To replay supplied samples privately, unzip the pilot files directly under pack/. Without it the pack test and sample replay skip.

|Suite|Initial|After parser fixes|
|---|---:|---:|
|Supplied conversations|289/300|300/300|
|Original harder cases|92/94|94/94|
|New multilingual set|60/100|100/100|

See docs/evaluation.txt for breakdowns. These are in-sample regression results. Only 130 supplied turn sequences are distinct. The JSONL harness uses Monday 21 Dec 2026 IST, a stub PIN service rejecting 999999, no LLM, simulated successful writes and a reminder clock. It compares requested action and applicable fields, including malformed PIN rejection. It does not assess linguistic quality or hidden cases. Tests separately exercise network faults and persistence. The dashboard reports (model token spend + outbound message spend) / cases with accepted rescue actions. True cost per incremental delivery requires final outcomes and a control group.

## Estimated ₹ per rescue

Use the messaging contract or invoice for MESSAGE_INR and the model billing statement for INPUT_INR_PER_M and OUTPUT_INR_PER_M. Convert to INR at the invoice exchange rate. No prices are hardcoded. For a free synthetic run, explicitly set applicable rates to zero only if verified. Missing required rates or zero rescues display a dash.

Example with **illustrative test inputs** only, one outbound message at ₹0.30, 1,000 input tokens at ₹100/million and 500 output tokens at ₹200/million for one accepted rescue give **₹0.50**. The denominator counts cases with accepted slot, address or payment changes. This excludes labour, hosting and failed model calls with no usage reported. Replayed eval cases can affect desk totals.

## Railway deployment with Neon

1. In a Railway project add the public GitHub source https://github.com/Anky72/India-AI-open on main. Select the root Dockerfile and one replica. Use the existing Neon Free database, with its pooled TLS connection string in DATABASE_URL. Do not provision a second database.
2. Set APP_KEY, OPS_PASSWORD and TMS_API_KEY privately using the configuration table. Keep APP_KEY stable across restarts. Set PORT=8000, ENABLE_EVAL_HOOKS=true, OUTREACH_LIMIT=10, REMINDER_MINUTES=30 and JOBS=true. Add GEMINI_API_KEY from an unbilled project for model fallback. Generate a Railway domain on port 8000. Never commit secrets.
3. Deploy latest commit and verify the active revision and /health. Run APP_URL=https://india-ai-open-production.up.railway.app python smoke.py with a private sandbox TMS_API_KEY. It schedules a synthetic shipment.
4. Check Railway and Neon account usage before running a demo. Quotas and trial credits depend on the account. Exhaustion can stop the service. Dashboard polling and retries can keep compute awake.
5. While running, the single worker caches the earliest pending deadline. It refreshes from Postgres at startup, on work changes, when due and at least every 30 minutes while awake. Automatic polling stops after detecting the configured outreach cap until restart. Eval requests remain independent.

Run `python -m pytest tests/test_round40.py -k 'test_round['` for the 40-message rules-only set. It scored 9/40 before and 40/40 after tuning. The separate eval/live50.tsv fixture contains language, reason, expected outcome and pipe-separated turns. Compare the proposed outcome and shipment timeline, including duplicates, before counting a pass.

### Restart behaviour

Case JSON stores the absolute reminder deadline, its original delay, the sent timestamp and the escalation deadline. The chat message and transition commit together. A reply or takeover cancels the deadline. The write_intent table holds payload, idempotency key, status, attempts and next retry time. A process restart preserves all of these in PostgreSQL. Startup and deadline-driven sweeps recover overdue work. The free service can sleep, so reminders and retries can run late until a request wakes it. No paid worker, scheduled service or disk is required.

Run python -m pytest tests/test_persistence.py against local SQLite or set TEST_POSTGRES_URL to a **dedicated empty test database** after migrating it. Never run this test against a live database. It creates synthetic cases and simulates an acknowledged return in a separate process.

Grader endpoints are POST /api/eval/conversations with awb and tms_api_key, then POST /api/eval/conversations/{conversation_id}/messages with text. Both return messages containing text. The first also returns conversation_id. A transport budget of 21 seconds bounds retry scheduling. Individual network stages have timeouts. Writes with uncertain acknowledgements remain pending for the scheduler. Permanent 4xx errors go to ops.

## Boundaries

- Webhook registration and scheduling under sustained load still need validation. Voice is a browser simulation only. No final-delivery feed verified.
- This is a WhatsApp-style web channel. Distribute links through a trusted channel. No WhatsApp provider, automated link dispatch or delivery receipts. A human can send chat messages, but courier corrections outside the bot require the TMS.
- Templates need native review. Rules are conservative and incomplete for free-form dates, mixed intent, cross-city moves and landmarks. Confirmations, abuse and opt-out rules need continued adversarial testing.
- Protect the database. Conversation history and intent payloads contain customer-provided data. Application access logs are disabled in the provided commands. Configure host redaction, retention, SSO, access controls, ingress quotas and isolation of grading traffic before production. The shared desk password is for this sandbox only. Human message filters cannot guarantee compliance.
- The outbox assumes TMS idempotency remains valid. No expiry contract was provided. Reconciliation compares timeline event type and present state. Independent courier edits may need manual review. Offset pagination can shift during a scan. Periodic rescans recover missed open cases.

Read docs/discovery.md, docs/walkthrough.md and docs/code_tour.md before the demo.

## Simulated outbound demo

Sign in, choose Demo chat, enable **Simulate follow-up call**, create the NDR and open Customer chat. Leave the tab open without replying. After eight seconds it sends the single reminder, then waits another eight seconds before showing an incoming call. The simulator uses accelerated time at any hour. It never dials a number, uses Twilio or needs a payment method. Standard cases are unchanged.

Answer for browser speech and an on-screen keypad. Audio depends on installed voices and browser playback permissions. Press 1 to select a valid day and slot, 2 to return, or 9 to opt out immediately. Opt-out suppresses that sandbox contact across shipments, so test it last. For delivery or return, review the proposal and press 1 to confirm or 0 to change. Confirmed changes use the sandbox TMS. Decline, hang up or wait for timeout to see escalation without a write. Inspect Timeline for the call and result.
