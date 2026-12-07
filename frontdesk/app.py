"""Single local entry point for the front-desk demos."""
import sys
from pathlib import Path
import streamlit as st

ROOT = Path(__file__).resolve().parent.parent
for folder in ('project-1-url-to-voice', 'project-2-voice-qa'):
    path = str(ROOT / folder)
    if path not in sys.path:
        sys.path.insert(0, path)

st.set_page_config(page_title='Front Desk Toolkit', page_icon='☎', layout='wide')
with st.sidebar:
    st.title('Front Desk Toolkit')
    st.caption('Local demo workspace')
    st.warning('Not ready for real customer use. Reminders are not sent.')

pages = [
    st.Page(str(ROOT / 'sandbox' / 'app.py'), title='Bloom sandbox', icon='🧪', url_path='sandbox'),
    st.Page(str(ROOT / 'project-1-url-to-voice' / 'app.py'), title='1 · Agent onboarding', icon='🌐', url_path='onboarding'),
    st.Page(str(ROOT / 'project-2-voice-qa' / 'app.py'), title='2 · Agent QA', icon='✅', url_path='qa'),
    st.Page(str(ROOT / 'project-3-booking-crm' / 'app.py'), title='3 · Booking and CRM', icon='📅', url_path='booking'),
    st.Page(str(ROOT / 'project-4-no-show' / 'app.py'), title='4 · Reminders', icon='🔔', url_path='reminders'),
    st.Page(str(ROOT / 'project-5-revenue-review' / 'app.py'), title='5 · Revenue review', icon='📊', url_path='revenue'),
]
st.navigation(pages).run()
