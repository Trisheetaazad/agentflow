import hashlib
import json
import html
import os
import queue
import threading
import time
import subprocess
import sys
from pathlib import Path

import pandas as pd
import streamlit as st
from pydantic import ValidationError
from onboarding.main import folder_for, normalize_url
from onboarding.models import BusinessProfile

ROOT = Path(__file__).resolve().parent
st.set_page_config(page_title='Voice Studio', page_icon='◉', layout='wide', initial_sidebar_state='collapsed')
st.markdown('''<style>
@import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700&family=Manrope:wght@500;600;700;800&display=swap');
.stApp {background:#f8f7ff;color:#1d2449;font-family:'DM Sans',sans-serif}
.block-container {max-width:1150px;padding-top:5rem;padding-bottom:5rem}
[data-testid="stHeader"] {background:#f8f7ff; color:#26315a}
[data-testid="stHeader"] button, [data-testid="stToolbar"] button {color:#173b30}
[data-testid="stWidgetLabel"] p, [data-testid="stWidgetLabel"] label {color:#274b3e!important;font-weight:600}
.stTabs [data-baseweb="tab"] {color:#456155!important;white-space:normal;height:auto;min-height:48px;padding:12px 16px}
.stTabs [aria-selected="true"] {color:#173f32!important}
.stTabs [data-baseweb="tab-list"] {gap:8px;flex-wrap:wrap}
[data-testid="stForm"] {background:#fff;border:1px solid #d8e4dc;border-radius:16px;padding:22px}
[data-testid="stCheckbox"] label {color:#274b3e}
[data-testid="stFormSubmitButton"] button[kind="primary"] p, [data-testid="stFormSubmitButton"] button[kind="primary"] {color:#ffffff!important}
[data-testid="stFormSubmitButton"] button[kind="primary"] {background:#6246e5;border-color:#6246e5}
.stTextInput input, .stTextArea textarea {background:#fff!important;color:#173b30!important;caret-color:#173b30}
.stTextInput input::placeholder, .stTextArea textarea::placeholder {color:#687c71!important}
[data-testid="stAlert"] p {color:inherit}
@media(max-width:640px){.block-container {padding-top:5rem} h1 {font-size:2.4rem!important} [data-testid="stForm"] {padding:14px}}
h1,h2,h3 {font-family:'Manrope',sans-serif;letter-spacing:-.04em;color:#142d29}
h1 {font-size:3.3rem!important;line-height:1.1!important}
.eyebrow {font-size:.72rem;letter-spacing:.16em;color:#4c7869;font-weight:800;text-transform:uppercase}
.hero-copy {font-size:1.05rem;color:#5e706a;max-width:650px;line-height:1.7}
.step {background:#f1eaff;border:1px solid #e3d8ff;border-radius:16px;padding:20px;min-height:118px}
.step strong {display:block;color:#183d32;margin:7px 0}.step span {color:#6a7d74;font-size:.85rem}
.stButton button[kind=primary] {background:#6246e5;border-color:#6246e5;color:white;border-radius:10px}
.stButton button {border-radius:10px}.stTabs [data-baseweb=tab] {font-weight:600}
.stTabs [data-baseweb=tab-highlight] {background-color:#316c55}
</style>''', unsafe_allow_html=True)
st.markdown('<div class="eyebrow">◉ &nbsp; Voice Studio &nbsp; / &nbsp; Admin workspace</div>', unsafe_allow_html=True)
st.title('A better first conversation.')
st.markdown('<p class="hero-copy">Turn a business website into a thoughtful voice agent. Gather the details, review what matters, and create a demo in minutes.</p>', unsafe_allow_html=True)
a,b,c=st.columns(3)
for col,number,title,detail in [(a,'01','Add a website','Collect useful pages and business details.'),(b,'02','Review the facts','Check prices, policies and missing information.'),(c,'03','Create your demo','Build an agent you can test in Retell.')]:
    color = {'01':'#eee8ff','02':'#ffe9dc','03':'#e1f3ec'}[number]
    col.markdown(f'<div class="step" style="background:{color}"><div class="eyebrow">Step {number}</div><strong>{title}</strong><span>{detail}</span></div>', unsafe_allow_html=True)
st.write('')
if 'step' not in st.session_state:
    st.session_state['step'] = 1
st.caption(f"STEP {st.session_state['step']} OF 3")
st.progress((st.session_state['step'] - 1) / 2)
if st.session_state['step'] == 1:
    st.subheader('Start with a website')
    st.caption('Use a public business website you have permission to use for a demo.')
    raw_url = st.text_input('Website URL', value=st.session_state.get('site_url', 'https://www.brooklyncitydental.com/'), placeholder='https://example.com/')
    try:
        url = normalize_url(raw_url) if raw_url else ''
        directory = folder_for(url) if url else None
    except ValueError:
        directory = None
        st.error('Enter a valid website address beginning with https://.')
    if directory and st.button('Read website', type='primary'):
        with st.status('Preparing the business profile…', expanded=True) as status:
            st.caption('New websites can take several minutes: we check robots.txt, read up to 15 pages at a polite pace, and ask Gemini to extract the details. Saved profiles load much faster.')
            progress = st.empty()
            lines = []
            process = subprocess.Popen([sys.executable, '-u', '-m', 'onboarding.main', 'prepare', url], cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1)
            events = queue.Queue()
            def read_output():
                for line in process.stdout:
                    events.put(line)
                events.put(None)
            threading.Thread(target=read_output, daemon=True).start()
            started = time.monotonic()
            finished = False
            try:
                while not finished:
                    try:
                        line = events.get(timeout=0.5)
                        if line is None:
                            finished = True
                        else:
                            lines.append(line)
                            progress.text(line.strip()[:300])
                    except queue.Empty:
                        if time.monotonic() - started > 300:
                            process.kill()
                            process.wait()
                            lines.append('The request timed out after 5 minutes. Try again.\n')
                            break
                code = process.wait()
            finally:
                if process.poll() is None:
                    process.kill()
                    process.wait()
            if code == 0:
                status.update(label='Profile ready to review', state='complete', expanded=False)
                st.session_state['site_url'] = url
                st.session_state['step'] = 2
                st.rerun()
            else:
                status.update(label='Could not finish processing', state='error', expanded=True)
            with st.expander('Run details'):
                st.code(''.join(lines))

else:
    url = st.session_state.get('site_url', '')
    directory = folder_for(url) if url else None
    path = directory / 'profile.json' if directory else None
    if not path or not path.exists():
        st.warning('Choose a website and prepare its profile first.')
        if st.button('Back to website'):
            st.session_state['step'] = 1
            st.rerun()
        st.stop()
    if st.session_state['step'] == 2:
        if st.button('← Back to website'):
            st.session_state['step'] = 1
            st.rerun()
        if path and path.exists():
            try:
                profile = BusinessProfile.model_validate_json(path.read_text(encoding='utf-8'))
            except (ValidationError, ValueError, OSError):
                st.error('This saved profile could not be read. Check its JSON or re-extract it.')
                st.stop()
            st.divider()
            st.subheader('Review the business details')
            st.caption('Check the original website before saving. Blank fields mean information was not found, and prices and policies need special care.')
            if profile.missing_fields:
                st.warning('Missing information: ' + ', '.join(profile.missing_fields))
            manifest_path = directory / 'pages' / 'manifest.json'
            manifest = json.loads(manifest_path.read_text()) if manifest_path.exists() else []
            originals = {p['url']:(directory/'pages'/p['file']).read_text(encoding='utf-8') for p in manifest if (directory/'pages'/p['file']).exists()}
            flagged = [e.value for e in [s.price for s in profile.services] + profile.policies if e.value and (not e.quote or e.source_url not in originals or e.quote not in originals[e.source_url])]
            if flagged:
                st.warning(f'{len(flagged)} price or policy source quotes could not be verified automatically. Check them against the website.')
            with st.expander('Read full extracted prices and policies'):
                st.caption('These are the extracted values and quotes. Compare them with the original source before saving.')
                for service in profile.services:
                    if service.price.value:
                        st.markdown('**' + service.name.replace('*', r'\*') + '**')
                        st.write('Price:', service.price.value)
                        if service.price.quote: st.write('Source quote:', service.price.quote)
                        if service.price.source_url: st.write('Source:', service.price.source_url)
                for policy in profile.policies:
                    if policy.value:
                        st.write('Policy:', policy.value)
                        if policy.quote: st.write('Source quote:', policy.quote)
                        if policy.source_url: st.write('Source:', policy.source_url)
            st.caption('To edit a table cell, double-click it. Scroll sideways in wide tables to see source links and quotes; the full text is also shown above.')
            with st.form('review-' + hashlib.sha256(url.encode()).hexdigest()[:10]):
                x,y=st.columns(2)
                name=x.text_input('Business name', value=profile.name or '')
                phone=y.text_input('Phone', value=profile.phone or '')
                address=x.text_input('Address', value=profile.address or '')
                timezone=y.text_input('Time zone', value=profile.timezone or '')
                st.markdown('**Opening hours**')
                hours=st.data_editor(pd.DataFrame([{'Day':k,'Hours':v} for k,v in profile.hours.items()],columns=['Day','Hours']), num_rows='dynamic',hide_index=True,width='stretch',key='hours-'+url)
                st.markdown('**Services and prices**')
                service_rows=[{'Service':s.name,'Description':s.description or '', 'Price':s.price.value or '', 'Duration':s.duration or '', 'Price source':s.price.source_url or '', 'Source quote':s.price.quote or ''} for s in profile.services]
                services=st.data_editor(pd.DataFrame(service_rows,columns=['Service','Description','Price','Duration','Price source','Source quote']),num_rows='dynamic',hide_index=True,width='stretch',key='services-'+url)
                st.markdown('**Policies**')
                policies=st.data_editor(pd.DataFrame([{'Policy':p.value or '', 'Source':p.source_url or '', 'Source quote':p.quote or ''} for p in profile.policies],columns=['Policy','Source','Source quote']),num_rows='dynamic',hide_index=True,width='stretch',key='policies-'+url)
                st.markdown('**Frequently asked questions**')
                faqs=st.data_editor(pd.DataFrame([{'Question':f.question,'Answer':f.answer,'Source':f.source_url or ''} for f in profile.faqs],columns=['Question','Answer','Source']),num_rows='dynamic',hide_index=True,width='stretch',key='faqs-'+url)
                rules=st.text_area('Booking information (one item per line)',value='\n'.join(profile.booking_rules))
                missing=st.text_area('Information still missing (one item per line)',value='\n'.join(profile.missing_fields))
                st.caption('First review the information, then tick the box below and click Save reviewed profile. This enables the Create agent button.')
                approved=st.checkbox('I have checked these facts against the source website.')
                saved=st.form_submit_button('Save reviewed profile', type='primary')
            def clean(value):
                return '' if pd.isna(value) else str(value).strip()
            if saved:
                if not approved:
                    st.error('Please check the facts and confirm your review before saving.')
                else:
                    try:
                        data={'name':name or None,'phone':phone or None,'address':address or None,'timezone':timezone or None,
                            'hours':{clean(r['Day']):clean(r['Hours']) for _,r in hours.iterrows() if clean(r['Day'])},
                            'services':[{'name':clean(r['Service']),'description':clean(r['Description']) or None,'duration':clean(r['Duration']) or None,'price':{'value':clean(r['Price']) or None,'source_url':clean(r['Price source']) or None,'quote':clean(r['Source quote']) or None}} for _,r in services.iterrows() if clean(r['Service'])],
                            'policies':[{'value':clean(r['Policy']),'source_url':clean(r['Source']) or None,'quote':clean(r['Source quote']) or None} for _,r in policies.iterrows() if clean(r['Policy'])],
                            'faqs':[{'question':clean(r['Question']),'answer':clean(r['Answer']),'source_url':clean(r['Source']) or None} for _,r in faqs.iterrows() if clean(r['Question']) and clean(r['Answer'])],
                            'booking_rules':[s.strip() for s in rules.splitlines() if s.strip()],'missing_fields':[s.strip() for s in missing.splitlines() if s.strip()]}
                        result=BusinessProfile.model_validate(data)
                        path.write_text(result.model_dump_json(indent=2),encoding='utf-8')
                        st.session_state['reviewed-'+url]=hashlib.sha256(path.read_bytes()).hexdigest()
                        st.session_state['step'] = 3
                        st.rerun()
                    except (ValidationError,ValueError,OSError) as e:
                        st.error(f'Could not save the profile: {e}')
            with st.expander('View source pages'):
                for page in manifest:
                    st.write(page['url'])

    elif st.session_state['step'] == 3:
        if st.button('← Back to review'):
            st.session_state['step'] = 2
            st.rerun()
        st.subheader('Create your demo agent')
        state_path=directory/'retell_resources.json'
        if state_path.exists():
            state=json.loads(state_path.read_text())
            if state.get('agent_id'):
                st.info('An agent already exists for this website: ' + state['agent_id'] + '. Changes saved here do not update it automatically. Open Retell to review or update it.')
        st.caption('Creating an agent uses your Retell account and may use credits. This demo cannot book appointments or send follow-ups.')
        reviewed=st.session_state.get('reviewed-'+url)==hashlib.sha256(path.read_bytes()).hexdigest()
        if st.button('Create agent in Retell', disabled=not reviewed):
            with st.spinner('Creating your demo agent…'):
                try:
                    result=subprocess.run([sys.executable,'-m','onboarding.main','create',url],cwd=ROOT,capture_output=True,text=True,timeout=180)
                    if result.returncode: st.error('Creation did not finish. Check Retell before retrying to avoid duplicates.')
                    else: st.success('Ready! Open Retell to review and test the agent.')
                    with st.expander('Creation details', expanded=True): st.code(result.stdout+result.stderr)
                except subprocess.TimeoutExpired: st.error('The request timed out. Check Retell before retrying to avoid duplicates.')
        if not reviewed: st.info('To enable this button: review the details above, tick the confirmation box, and click Save reviewed profile.')



if st.session_state['step'] == 3:
    with st.expander('Website installation (admin only)'):
        st.write('After you review and test the agent, add the Retell voice widget to the business website you own or are authorized to edit. Visitors will see the voice widget, not this admin builder.')
        st.write('In Retell, create a public key and allow the business website domain. Publish the reviewed agent if required, then add this snippet inside the website’s HTML before the closing </head> tag.')
        st.caption('The public key is intended for browser use. Never put your secret Retell API key or Gemini API key in website code. Calls use your Retell credits.')
        public_key = os.getenv('RETELL_PUBLIC_KEY', '').strip()
        if public_key and public_key == os.getenv('RETELL_API_KEY', '').strip():
            st.error('RETELL_PUBLIC_KEY is set to the secret API key. Replace it with a Retell public key before using this snippet.')
            public_key = ''
        agent_id = ''
        if directory and (directory / 'retell_resources.json').exists():
            agent_id = json.loads((directory / 'retell_resources.json').read_text()).get('agent_id', '')
        public_key = public_key or 'YOUR_RETELL_PUBLIC_KEY'
        agent_id = agent_id or 'YOUR_RETELL_AGENT_ID'
        snippet = f"""<script
      id="retell-widget"
      type="module"
      src="https://dashboard.retellai.com/retell-widget-v2.js"
      data-voice-public-key="{html.escape(public_key, quote=True)}"
      data-voice-agent-id="{html.escape(agent_id, quote=True)}"
      data-title="How can we help?"
      data-fab-text="Talk to us"
    ></script>"""
        st.code(snippet, language='html')
        if public_key == 'YOUR_RETELL_PUBLIC_KEY':
            st.info('Add RETELL_PUBLIC_KEY to the workspace .env file and restart the app to fill in the public key. Do not use your secret API key.')
        if agent_id == 'YOUR_RETELL_AGENT_ID':
            st.info('Create and review an agent for this website to fill in the agent ID.')

