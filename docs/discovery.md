# Recovery pilot · five days
The Gurugram desk has 40 people working from spreadsheets. First attempts fail on ~18% of COD orders. Calls reach ~35% of those customers and often come after a return decision. Each return costs a brand ₹150–200. Customers need a low-effort correction in their language. Couriers need one authoritative instruction. Desk agents need the original request, write status and a way to intervene. Brand leads need evidence of delivery and cost.

## Proposed workflow
Poll open failures and use webhook notifications to accelerate discovery. Open a private web chat, ask one reason-specific question and show the precise proposed change. Confirm before booking, updating an address, requesting prepaid or returning an order. Suppress on STOP immediately. Remind once after silence, then queue for humans. Reconcile uncertain writes before retrying. Keep case history for desk review.

## Decision after four weeks
Compare matched pilot and call-only cohorts by brand, city, reason and attempt. Freeze cohorts until delivery or final return. Verify the client's 31% baseline denominator before comparing final returns / eligible NDRs with the <24% target. Measure deliveries on the next attempt / completed second attempts (>70%), median failure-to-confirmed-resolution (<2h), outreach within 30 minutes / all failures (goal 100%), and spend / incremental deliveries (≤₹10). Separate chat availability, actual reach and reply. Baselines beyond call reach and RTO require instrumentation. A scheduled rescue is a leading indicator only.

## Boundaries and risks
Pilot covers five reasons, four language modes, existing-city corrections and web chat. No refunds, discount negotiation, direct payments, routing, voice or real WhatsApp transport. Dropped webhooks require polling. Lost acknowledgments can penalise drivers, so preserve write keys and escalate ambiguity. Limit access to address data. Review native templates before rollout. Stop rollout for duplicate bookings or post-opt-out outreach.

## Decisions for the client
1,015 of 2,000 records are second attempts. Does attempt two need supervisor approval? What is the daily cutoff for same-day slots? Who owns cross-city changes and how long may chat data be kept? How will customers receive secure chat links and how will final delivery events reach us?
