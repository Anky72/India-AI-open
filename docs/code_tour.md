# Read the code in this order

1. **app/main.py** connects the FastAPI routes. Start with begin → start. The customer token doubles as a random conversation ID. The key supplied by the evaluator is encrypted before it is stored. A contact fingerprint applies STOP across shipments for that tenant.
2. **app/flow.py** holds the decision tree. The draft is like an unsent form. A yes writes only when the previous state was confirming. A change shows another summary. STOP bypasses the ordinary confirmation rule.
3. **app/rules.py** recognises language, dates, slots, PINs and phrases. **app/templates.py** contains the bot’s words. **brands.json** overrides defaults at conversation creation. The optional **app/provider.py** removes known shipment words and likely personal details before classifying an unclear message. The model can propose a draft. A separate customer confirmation is required to change the shipment.
4. **app/db.py** defines cases, write intents and suppressed contacts. Alembic creates these tables. The JSON event list is a per-case history. Treat it as private customer data.
5. **app/tms.py** shares a rolling quota per key. prepare commits the intended change first. send reuses its key. If a response disappears, check compares the current shipment and timeline before another attempt. The next successful change increments the revision, so A → B → A has three different keys.
6. **app/main.py** also runs the timer. poll scans open pages. The webhook triggers the same fetch because its body is untrusted. maintenance sends one reminder, escalates silence and retries due intents. A human takeover pauses automation except STOP.
7. **web/src/main.jsx** chooses the desk or customer view from the URL fragment. The browser refreshes every four seconds. **app/metrics.py** computes the dashboard from stored cases. **web/src/style.css** handles layout and phone sizes.
8. **tests/** checks the API and fault conditions with local substitutes. **eval/run.py** exercises extraction and confirmation under a fixed calendar. **smoke.py** actually books one sandbox shipment. **setup_demo.py** creates a private local environment file.

## Debug a complaint
Find the AWB, compare the last summary with the customer's response and read the action, attempts, HTTP results and timeline matches. Inspect the TMS before any manual correction. Use takeover for a new conversation. The desk cannot reverse a courier instruction on its own.
