# Front Desk Toolkit

Run from the workspace root:

```bash
.venv/bin/streamlit run frontdesk/app.py --server.address 127.0.0.1 --server.port 8507
```

Select the five tools in the sidebar. The onboarding profile and agent ID can be used by QA. New bookings in the local demo create appointment and reminder records in `data/frontdesk.sqlite3`; the reminders page can update them, and the revenue page shows local appointment status counts. Reminders are not sent. Older records from the separate prototype databases are not imported.

The Bloom sandbox page is a separate fictional workflow held in the current Streamlit session's memory. It has service durations, New York opening hours, booking conflicts, local CRM data, reminders, simulated replies, waitlist offers and illustrative monthly metrics. Reset or a server restart clears its data. It makes no provider calls. This sandbox does not connect the actual voice agent or crawler to booking, and it does not validate production integrations.

This is a local single-user demo, not a production service. Booking uses a fixed 30-minute window and does not enforce business hours or real calendar availability. Cancelling a booking releases its local slot. STOP records an opt-out and removes pending simulated reminders. Reschedule requests do not change a booking. Revenue figures are assumptions. The agent is not connected to booking functions. Do not expose this app or use real customer data.

Before real use, the application needs authenticated access and business isolation, a secure persistent database and backups, reviewed business-specific hours and service durations, calendar/CRM integrations with authenticated webhooks and idempotent retries, a rescheduling flow, and a durable worker to send reminders. SMS also needs a configured provider, consent, opt-out handling and applicable sender registration. Secrets must be stored securely. A deployment must be tested end to end with authorized accounts and monitored; a running Streamlit page alone does not make the system production ready.
