# Booking + CRM integration demo

A local Streamlit prototype saves fictional bookings and lead records in SQLite. It normalizes times to UTC, rejects duplicate slots and makes repeated identical call IDs idempotent. Conflicting reuse of a call ID is rejected.

From the workspace root: `.venv/bin/streamlit run project-3-booking-crm/app.py`. Use the form with fictional details. Data is stored in the workspace-root `data/frontdesk.sqlite3` and can be deleted to reset the demo.

This is not the Notion plan's minimum integration: there is no Cal.com availability or booking, CRM API, post-call extraction, Retell function endpoint, authentication, or live call. Slot availability is not checked against business hours. Do not use with customers. Provider credentials, documented APIs, webhook security and a real authorized end-to-end test are required for that milestone.
