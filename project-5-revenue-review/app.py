"""Assumption-based revenue review. Figures are estimates, not observed results."""
import html
import math
import sqlite3
from pathlib import Path
import streamlit as st

def calculate(calls, answer_rate, booking_rate, value, bookings, no_show_rate):
    values=(calls,answer_rate,booking_rate,value,bookings,no_show_rate)
    if any(not isinstance(x, (int, float)) or not math.isfinite(x) for x in values): raise ValueError('Enter finite numeric values.')
    if calls < 0 or value < 0 or bookings < 0 or any(not 0 <= x <= 1 for x in (answer_rate,booking_rate,no_show_rate)): raise ValueError('Counts and values must be non-negative and rates must be between 0 and 1.')
    missed=calls*(1-answer_rate)*booking_rate*value
    no_show=bookings*no_show_rate*value
    return missed,no_show

def main():
    st.title('Revenue review generator')
    st.info('All figures are estimates based on your assumptions. Loss categories may overlap; do not add them without checking.')
    business=st.text_input('Business name','Example business')
    website=st.text_input('Website (for reference)')
    calls=st.number_input('Monthly inbound calls',min_value=0,value=500)
    answer=st.slider('Calls answered (%)',0,100,75)/100
    rate=st.slider('Assumed booking rate for missed calls (%)',0,100,30)/100
    value=st.number_input('Average booking value ($)',min_value=0.0,value=150.0)
    bookings=st.number_input('Monthly bookings',min_value=0,value=100)
    no_show=st.slider('No-show rate (%)',0,100,10)/100
    missed,loss=calculate(calls,answer,rate,value,bookings,no_show)
    st.metric('Estimated missed-call opportunity / month',f'${missed:,.2f}')
    st.metric('Estimated no-show value / month',f'${loss:,.2f}')
    st.write(f'Annual estimates: missed calls ${missed*12:,.2f}; no-shows ${loss*12:,.2f}. These are gross potential values, not profit or guaranteed recoverable revenue.')
    st.caption('Missed calls = calls × (1 − answer rate) × assumed booking rate × average value. No-show value = bookings × no-show rate × average value.')
    report=f'''<!doctype html><html><head><meta charset="utf-8"><title>Revenue review</title><style>body{{font:16px sans-serif;max-width:760px;margin:3em auto;line-height:1.5}} @media print{{button{{display:none}}}}</style></head><body><button onclick="window.print()">Print / save as PDF</button><h1>Revenue review: {html.escape(business)}</h1><p>Website: {html.escape(website)}</p><p>Estimates based on assumptions; not observed results. Categories may overlap.</p><p>Missed-call opportunity: ${missed:,.2f}/month; ${missed*12:,.2f}/year.</p><p>No-show value: ${loss:,.2f}/month; ${loss*12:,.2f}/year.</p><h2>Assumptions</h2><p>Monthly calls: {calls}; answered: {answer:.0%}; assumed booking rate: {rate:.0%}; average booking value: ${value:,.2f}; monthly bookings: {bookings}; no-show rate: {no_show:.0%}.</p><p>Missed-call opportunity = calls × (1 − answer rate) × booking rate × average value. No-show value = bookings × no-show rate × average value.</p><p>Gross potential values, not profit or guaranteed recoverable revenue.</p></body></html>'''
    st.download_button('Download printable report',report,'revenue-review.html','text/html')
    st.divider()
    st.subheader('Local demo activity')
    db_path = Path(__file__).resolve().parent.parent / 'data' / 'frontdesk.sqlite3'
    if db_path.exists():
        with sqlite3.connect(db_path) as db:
            try:
                rows = db.execute('SELECT status, COUNT(*) FROM appointments GROUP BY status').fetchall()
                st.write('Simulated appointment statuses:', dict(rows))
                st.caption('These are local demo records, not verified revenue or live bookings.')
            except sqlite3.OperationalError:
                st.info('No demo appointments yet.')
    else:
        st.info('No demo appointments yet.')
if __name__=='__main__': main()
