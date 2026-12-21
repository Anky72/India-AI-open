# Five-minute walkthrough

1. Sign in and choose Demo chat → Address issue → Hindi. Open Customer chat in a second window. Send “Flat 8, Lake Road”, “near Park”, then “40001”. Show that only the PIN needs fixing. Send “400013” and check the city before confirming. Inspect the timeline. There should be one address update and no automatic booking.
2. Create an unreachable case. Enter “kal nahi, parso subah”. If that day is Sunday, choose a listed date. Change the slot before saying yes. Send yes twice. Compare the timeline with the sandbox GET shipment. Show the automated lost-acknowledgment test.
3. Take over a new case. Show a customer message, a human reply and release. Use STOP last because the sandbox may reuse phone numbers. Open the metrics definitions and explain why pending prepaid and delivery are different.

## Explain a wrong booking to Ritu
Use this hypothetical incident for role-play.

**Ritu** — Why did the driver go on Tuesday when the customer asked for Wednesday?

**Engineer** — The customer wrote “kal nahi, parso” on Monday. Our old parser kept the first date. The customer replied yes to a summary showing Tuesday. That confirmation didn’t catch the mistake. One unnecessary run may have cost the driver time and exposed them to a penalty. I’ll ask dispatch to remove the Tuesday stop, protect the driver from a penalty, and have the desk confirm Wednesday directly before changing the booking. I will verify the final run sheet.

**Ritu** — How many others are affected?

**Engineer** — We know about this shipment. I'll check every booking from the affected release where the customer mentioned multiple dates or a negation, compare the original chat with the courier instruction, and report the count and corrections today. Until reviewed, route those cases to the desk. Add a regression for each missed phrasing and require a fresh confirmation after edits. Retry protection prevents duplicate writes. It cannot detect a wrong date.

## Pilot choices
A single worker makes the locks and quota understandable. A database outbox survives restarts. At higher volume use a shared queue, distributed rate budget and shipment-level database locks. Web chat demonstrates customer interaction cheaply. Before a real rollout, integrate a consented channel and track sent, received and read receipts. Never count an opened case as a delivered parcel.

## Week one
Randomise eligible shipments within brand, reason, city and attempt strata between chat and the existing call desk. Assign repeat customers consistently. Respect suppression in both arms. Review daily cohorts after equal follow-up windows.

|Measure|Definition and action|
|---|---|
|Reach and reply|Time from failure to first delivered invitation, share within 30 minutes and unique replies within 24h / contacted. Split by language and missing preference.|
|Re-attempt success|Next attempts delivered / completed next attempts in each arm. Also compare deliveries / all assigned to avoid selection bias. Keep pending cases separate.|
|Wrong writes|Confirmed changes inconsistent with verified intent / audited changes. Inspect all complaints and sample ordinary cases. Pause automation for duplicates or post-STOP outreach.|
|Desk pressure|Cases with a takeover / assigned cases, queue age p90 and reason for escalation.|
|Opt-out|Unique suppressed customers / contacted customers. Audit subsequent messages.|
|Economics|Channel, model and labour spend / incremental deliveries vs control. Show uncertainty and actual RTO outcomes when cohorts mature. Investigate spend above ₹10 per rescue.|
