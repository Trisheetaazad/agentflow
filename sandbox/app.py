"""Interactive sandbox for fictional Bloom Dental data."""
import sys
from pathlib import Path
from datetime import datetime, timedelta
from uuid import uuid4
import streamlit as st
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from sandbox.engine import Sandbox, SERVICES, TZ, metrics

st.title('Bloom Dental sandbox')
st.info('Fictional data only. Bookings, CRM records, reminders and messages live in this browser session on the server and never contact external services. Resetting or restarting clears them.')
if 'bloom_sandbox' not in st.session_state: st.session_state.bloom_sandbox=Sandbox()
s=st.session_state.bloom_sandbox
if st.button('Reset sandbox'): st.session_state.bloom_sandbox=Sandbox(); st.rerun()
default_day=datetime.now(TZ).date()+timedelta(days=1)
while default_day.weekday()==6:
    default_day+=timedelta(days=1)
with st.form('sandbox_booking'):
    name=st.text_input('Customer name','Emma Wilson'); phone=st.text_input('Phone','+12125550101')
    service=st.selectbox('Service',list(SERVICES),format_func=lambda x: f'{SERVICES[x][0]} · {SERVICES[x][2]} minutes')
    day=st.date_input('Appointment date',default_day); hour=st.time_input('Appointment time',datetime.strptime('09:00','%H:%M').time())
    if st.form_submit_button('Book simulated appointment'):
        try: st.success('Saved '+s.book(uuid4().hex,uuid4().hex,name,phone,service,datetime.combine(day,hour,tzinfo=TZ))['id'])
        except ValueError as e: st.error(str(e))
if s.appointments:
    st.subheader('Appointments')
    st.dataframe([{**a,'reminders':len(a['reminders'])} for a in s.appointments.values()])
    st.caption('Simulate a customer SMS response. C or Yes confirms, R requests rescheduling, X cancels, and STOP opts out. No message is sent.')
    with st.form('sandbox_reply'):
        appointment=st.selectbox('Appointment',list(s.appointments)); reply=st.text_input('Simulated reply','C')
        if st.form_submit_button('Apply reply'):
            try: st.success(s.reply(appointment,reply))
            except ValueError as e: st.error(str(e))
    st.subheader('Waitlist simulator')
    with st.form('waitlist_add'):
        wait_name=st.text_input('Waitlist name','Ava Thomas'); wait_phone=st.text_input('Waitlist phone','+12125550107')
        wait_service=st.selectbox('Requested service',list(SERVICES),format_func=lambda x: SERVICES[x][0]); weekday=st.selectbox('Preferred day',range(7),format_func=lambda x: ['Monday','Tuesday','Wednesday','Thursday','Friday','Saturday','Sunday'][x])
        if st.form_submit_button('Add to waitlist'):
            if not all((wait_name.strip(),wait_phone.strip())): st.error('Complete the waitlist details.')
            else: s.waitlist.append({'customer_id':uuid4().hex,'name':wait_name,'phone':wait_phone,'service_id':wait_service,'weekday':weekday}); st.success('Added to local waitlist.')
    st.json(s.waitlist)
    cancelled=[a['id'] for a in s.appointments.values() if a['status']=='cancelled']
    if cancelled:
        with st.form('waitlist_offer'):
            cancelled_id=st.selectbox('Cancelled slot',cancelled)
            if st.form_submit_button('Find waitlist match'):
                match=s.offer_waitlist(cancelled_id)
                st.success('Simulated offer created for '+match['name']) if match else st.info('No matching waitlist entry.')
    if s.messages:
        with st.form('waitlist_accept'):
            offer=st.selectbox('Simulated offer',range(len(s.messages)),format_func=lambda i: s.messages[i]['text'])
            if st.form_submit_button('Simulate YES reply'):
                try:
                    msg=s.messages[offer]; st.success('Booked '+s.accept_waitlist(msg['appointment_id'],msg['customer_id'])['id'])
                except (ValueError,StopIteration): st.error('Offer is no longer available.')
    st.subheader('Local CRM'); st.json(s.crm)
    st.subheader('Simulated message inbox'); st.json(s.messages)
st.subheader('Illustrative January–June metrics')
st.json(metrics())
