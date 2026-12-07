# No-show recovery demo

A local Streamlit prototype schedules future 24-hour, 2-hour and 1-hour reminders in SQLite and simulates C/R/X replies. Cancel or reschedule removes pending reminders. Times are stored in UTC.

From the workspace root: `.venv/bin/streamlit run project-4-no-show/app.py`. Use fictional details. Delete the workspace-root `data/frontdesk.sqlite3` to reset the demo.

No reminders are actually sent, and the app does not run a background scheduler or accept webhooks. Twilio, Cal.com, opt-outs, quiet hours, waitlist and a verified-phone test remain to be implemented. This does not yet meet the Notion plan's minimum live SMS demonstration and must not be used for customer communications.
