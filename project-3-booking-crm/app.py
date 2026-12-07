"""Local booking and CRM demo. All data is fictional and stored in SQLite."""
import sqlite3
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path
import streamlit as st

DB = Path(__file__).resolve().parent.parent / 'data' / 'frontdesk.sqlite3'
DB.parent.mkdir(exist_ok=True)

def connection():
    db = sqlite3.connect(DB)
    db.executescript('''CREATE TABLE IF NOT EXISTS bookings (id INTEGER PRIMARY KEY, call_id TEXT UNIQUE NOT NULL, name TEXT NOT NULL, phone TEXT NOT NULL, start_utc TEXT NOT NULL); CREATE TABLE IF NOT EXISTS leads (phone TEXT PRIMARY KEY, name TEXT NOT NULL, summary TEXT NOT NULL); CREATE TABLE IF NOT EXISTS appointments (id INTEGER PRIMARY KEY, name TEXT NOT NULL, phone TEXT NOT NULL, start_utc TEXT NOT NULL, status TEXT NOT NULL, booking_id INTEGER UNIQUE); CREATE TABLE IF NOT EXISTS reminders (id INTEGER PRIMARY KEY, appointment_id INTEGER NOT NULL, send_utc TEXT NOT NULL, sent INTEGER NOT NULL DEFAULT 0); CREATE TABLE IF NOT EXISTS sms_opt_outs (phone TEXT PRIMARY KEY);''')
    # Older demo databases enforced unique start times even for cancelled bookings.
    indexes = db.execute('PRAGMA index_list(bookings)').fetchall()
    if any(row[2] and [c[2] for c in db.execute(f'PRAGMA index_info("{row[1]}")')] == ['start_utc'] for row in indexes):
        with db:
            db.execute('ALTER TABLE bookings RENAME TO bookings_old')
            db.execute('CREATE TABLE bookings (id INTEGER PRIMARY KEY, call_id TEXT UNIQUE NOT NULL, name TEXT NOT NULL, phone TEXT NOT NULL, start_utc TEXT NOT NULL)')
            db.execute('INSERT INTO bookings SELECT * FROM bookings_old')
            db.execute('DROP TABLE bookings_old')
    return db

def book(call_id, name, phone, start):
    if not all((call_id.strip(), name.strip(), phone.strip())): raise ValueError('Call ID, name and phone are required.')
    phone = phone.strip()
    if not re.fullmatch(r'\+?[0-9][0-9 ()-]{6,20}', phone) or not 7 <= len(re.sub(r'\D', '', phone)) <= 15: raise ValueError('Enter a valid phone number.')
    phone = re.sub(r'\D', '', phone)
    if start.tzinfo is None or start.utcoffset() is None: raise ValueError('Time must include a timezone.')
    timestamp = start.astimezone(timezone.utc).isoformat()
    with connection() as db:
        db.execute('BEGIN IMMEDIATE')
        prior = db.execute('SELECT id, name, phone, start_utc FROM bookings WHERE call_id=?', (call_id,)).fetchone()
        if prior:
            if prior[1:] != (name, phone, timestamp): raise ValueError('This call ID was already used for different booking details.')
            return prior[0]
        new_start = start.astimezone(timezone.utc)
        for (existing,) in db.execute("SELECT b.start_utc FROM bookings b LEFT JOIN appointments a ON a.booking_id=b.id WHERE a.id IS NULL OR a.status != 'cancelled'"):
            existing_start = datetime.fromisoformat(existing).astimezone(timezone.utc)
            if new_start < existing_start + timedelta(minutes=30) and existing_start < new_start + timedelta(minutes=30):
                raise ValueError('That time overlaps an existing 30-minute appointment.')
        try:
            cur = db.execute('INSERT INTO bookings(call_id,name,phone,start_utc) VALUES (?,?,?,?)', (call_id,name,phone,timestamp))
        except sqlite3.IntegrityError as e: raise ValueError('That slot has already been booked.') from e
        db.execute('INSERT INTO leads VALUES (?,?,?) ON CONFLICT(phone) DO UPDATE SET name=excluded.name, summary=excluded.summary', (phone,name,f'Booked {timestamp}'))
        appt = db.execute('INSERT INTO appointments(name,phone,start_utc,status,booking_id) VALUES (?,?,?,?,?)', (name,phone,timestamp,'booked',cur.lastrowid))
        opted_out = db.execute('SELECT 1 FROM sms_opt_outs WHERE phone=?', (phone,)).fetchone()
        for hours in (() if opted_out else (24,2,1)):
            due = new_start - timedelta(hours=hours)
            if due > datetime.now(timezone.utc):
                db.execute('INSERT INTO reminders(appointment_id,send_utc) VALUES (?,?)', (appt.lastrowid, due.isoformat()))
        return cur.lastrowid

def main():
    st.title('Booking + CRM demo')
    st.warning('Local simulation with fictional data. No calendar, CRM, voice agent, or webhook is connected. Bookings schedule simulated reminders.')
    st.caption('Appointments are 30 minutes long. Times must include a timezone.')
    with st.form('booking'):
        call_id=st.text_input('Call ID', 'demo-call-1'); name=st.text_input('Caller name', 'Demo Caller'); phone=st.text_input('Phone', '555-0100')
        start=st.text_input('Appointment time (ISO 8601 with timezone)', (datetime.now(timezone.utc)+timedelta(days=1)).replace(microsecond=0).isoformat())
        submitted=st.form_submit_button('Book')
    if submitted:
        try: st.success(f'Booking #{book(call_id,name,phone,datetime.fromisoformat(start))} saved.')
        except ValueError as e: st.error(str(e))
    with connection() as db:
        st.subheader('Bookings (UTC)'); st.dataframe(db.execute('SELECT id, call_id, name, phone, start_utc FROM bookings').fetchall())
        st.subheader('CRM leads'); st.dataframe(db.execute('SELECT name, phone, summary FROM leads').fetchall())
if __name__ == '__main__': main()
