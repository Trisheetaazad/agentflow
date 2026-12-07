"""Offline reminder scheduling and reply simulation; no SMS is sent."""
import sqlite3
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path
import streamlit as st

DB=Path(__file__).resolve().parent.parent/'data'/'frontdesk.sqlite3'
DB.parent.mkdir(exist_ok=True)
def connection():
    db=sqlite3.connect(DB)
    db.executescript('''CREATE TABLE IF NOT EXISTS appointments (id INTEGER PRIMARY KEY, name TEXT NOT NULL, phone TEXT NOT NULL, start_utc TEXT NOT NULL, status TEXT NOT NULL, booking_id INTEGER UNIQUE); CREATE TABLE IF NOT EXISTS reminders (id INTEGER PRIMARY KEY, appointment_id INTEGER NOT NULL, send_utc TEXT NOT NULL, sent INTEGER NOT NULL DEFAULT 0); CREATE TABLE IF NOT EXISTS sms_opt_outs (phone TEXT PRIMARY KEY);''')
    return db

def create(name, phone, start):
    if not name.strip() or not phone.strip(): raise ValueError('Name and phone are required.')
    phone=re.sub(r'\D', '', phone)
    if not 7 <= len(phone) <= 15: raise ValueError('Enter a valid phone number.')
    if start.tzinfo is None or start.utcoffset() is None: raise ValueError('Time must include a timezone.')
    start=start.astimezone(timezone.utc)
    if start <= datetime.now(timezone.utc): raise ValueError('Appointment must be in the future.')
    with connection() as db:
        cur=db.execute('INSERT INTO appointments(name,phone,start_utc,status) VALUES (?,?,?,?)',(name,phone,start.isoformat(),'booked'))
        opted_out=db.execute('SELECT 1 FROM sms_opt_outs WHERE phone=?',(phone,)).fetchone()
        for hours in (() if opted_out else (24,2,1)):
            due=start-timedelta(hours=hours)
            if due > datetime.now(timezone.utc): db.execute('INSERT INTO reminders(appointment_id,send_utc) VALUES (?,?)',(cur.lastrowid,due.isoformat()))
        return cur.lastrowid

def reply(appointment_id, text):
    if text.strip().lower() == 'stop':
        with connection() as db:
            row=db.execute('SELECT phone FROM appointments WHERE id=?',(appointment_id,)).fetchone()
            if not row: raise ValueError('Appointment not found.')
            db.execute('INSERT OR IGNORE INTO sms_opt_outs(phone) VALUES (?)',(row[0],))
            db.execute('DELETE FROM reminders WHERE sent=0 AND appointment_id IN (SELECT id FROM appointments WHERE phone=?)',(row[0],))
        return 'opted out'
    choices={'c':'confirmed','yes':'confirmed','r':'reschedule requested','x':'cancelled','cancel':'cancelled'}
    status=choices.get(text.strip().lower())
    if not status: raise ValueError('Use C, R, X, yes or cancel.')
    with connection() as db:
        row=db.execute('SELECT status FROM appointments WHERE id=?',(appointment_id,)).fetchone()
        if not row: raise ValueError('Appointment not found.')
        if row[0] not in ('booked','confirmed'): raise ValueError('This appointment cannot accept that reply.')
        db.execute('UPDATE appointments SET status=? WHERE id=?',(status,appointment_id))
        if status in ('cancelled','reschedule requested'): db.execute('DELETE FROM reminders WHERE appointment_id=? AND sent=0',(appointment_id,))
    return status

def main():
    st.title('No-show recovery demo'); st.warning('Offline simulation: reminders are stored but not sent. Use fictional data.')
    with st.form('new'):
        name=st.text_input('Name','Demo Caller'); phone=st.text_input('Phone','555-0100'); start=st.text_input('Appointment time (ISO 8601 with timezone)',(datetime.now(timezone.utc)+timedelta(days=2)).replace(microsecond=0).isoformat()); submitted=st.form_submit_button('Schedule')
    if submitted:
        try: st.success(f'Appointment #{create(name,phone,datetime.fromisoformat(start))} created.')
        except ValueError as e: st.error(str(e))
    with st.form('reply'):
        appointment_id=st.number_input('Appointment ID',min_value=1,step=1); response=st.text_input('Simulated reply (C, R, X, STOP)'); sent=st.form_submit_button('Apply reply')
    if sent:
        try: st.success(reply(appointment_id,response))
        except ValueError as e: st.error(str(e))
    with connection() as db:
        st.subheader('Appointments'); st.dataframe(db.execute('SELECT * FROM appointments').fetchall())
        st.subheader('Scheduled reminders (UTC)'); st.dataframe(db.execute('SELECT * FROM reminders').fetchall())
if __name__=='__main__': main()
