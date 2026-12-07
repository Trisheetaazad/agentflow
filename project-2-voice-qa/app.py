import json
import os
import subprocess
import sys
from datetime import datetime
from pathlib import Path

import pandas as pd
import streamlit as st
from dotenv import load_dotenv
from engine import compare

ROOT=Path(__file__).resolve().parent
load_dotenv(ROOT.parent/'.env')
st.set_page_config(page_title='Voice QA Studio',page_icon='✳',layout='wide')
st.markdown('''<style>
.stApp{background:#f8f7ff;color:#282143}.block-container{max-width:1050px;padding-top:4rem}
[data-testid="stHeader"]{background:#f8f7ff}h1,h2,h3{letter-spacing:-.035em;color:#282143}
.stButton button[kind=primary]{background:#6246e5;color:#fff;border:0;border-radius:10px}
</style>''',unsafe_allow_html=True)
st.caption('✳  VOICE QA STUDIO  /  PROJECT 02')
st.title('A better agent starts with better questions.')
st.write('An Ollama caller talks to your Retell agent in text. Rule checks and a Gemini judge assess the conversation.')
st.info('This is a local demo. Text tests use Retell and Gemini credits. AI judgments can be wrong; review the source facts and transcripts yourself. Audio and real bookings are not tested.')
profiles=sorted((ROOT.parent/'project-1-url-to-voice'/'data').glob('*/profile.json'))
if not profiles:
 st.warning('Create a business profile in Project 1 first.')
 st.stop()
options={}
for p in profiles:
 try:
  data=json.loads(p.read_text(encoding='utf-8'))
  options[f"{data.get('name') or p.parent.name} · {p.parent.name}"]=p
 except (OSError,ValueError):
  continue
if not options:
 st.error('No readable profiles were found.')
 st.stop()
selected=st.selectbox('Business profile',list(options))
profile=options[selected]
resource=profile.parent/'retell_resources.json'
def agent_for(path):
 try: return json.loads(path.read_text(encoding='utf-8')).get('agent_id','')
 except (OSError,ValueError): return ''
default=agent_for(resource)
agent_id=st.text_input('Retell agent ID',value=default,placeholder='agent_…',help='The Project 1 agent ID appears automatically when it is available.')
count=st.slider('Number of test scenarios',1,32,3,help='Start small to check your usage, then run more scenarios.')
max_turns=st.slider('Maximum caller turns per scenario',1,20,4,help='More turns use more Retell credits. The caller can finish earlier.')
caller_model=st.text_input('Local Ollama caller model',value='qwen2.5-coder:3b')
st.caption('Start Ollama before testing. Real voice and live booking are not tested.')
scenarios=json.loads((ROOT/'scenarios.json').read_text(encoding='utf-8'))
with st.expander('Preview the test scenarios'):
 st.dataframe(pd.DataFrame([{'ID':c['id'],'Category':c['category'],'Question':c['turns'][0]} for c in scenarios[:count]]),hide_index=True,width='stretch')
confirmed=st.checkbox('I reviewed the business profile and understand this run uses API credits.')
if st.button('Run text tests',type='primary',disabled=not confirmed or not agent_id):
 output=ROOT/'runs'/datetime.now().strftime('%Y%m%d-%H%M%S-%f')
 with st.spinner(f'Running {count} scenarios. Each may take a little while…'):
  try:
   p=subprocess.run([sys.executable,str(ROOT/'qa.py'),'--agent-id',agent_id,'--profile',str(profile),'--limit',str(count),'--output',str(output),'--caller-model',caller_model,'--max-turns',str(max_turns)],cwd=ROOT,capture_output=True,text=True,timeout=max(300,120*count))
   if p.returncode: st.error('The test run did not finish. See details below.')
   else: st.success('Run complete. Review the results below.')
   with st.expander('Run details'): st.code(p.stdout+p.stderr)
   if (output/'results.json').exists(): st.session_state['qa_report']=str(output)
  except subprocess.TimeoutExpired: st.error('The run timed out. Any completed results are saved in the runs folder.')
run_dirs=sorted((ROOT/'runs').glob('*/results.json'),reverse=True) if (ROOT/'runs').exists() else []
if run_dirs:
 labels={p.parent.name:p for p in run_dirs}
 current=Path(st.session_state['qa_report']).name if 'qa_report' in st.session_state else next(iter(labels))
 chosen=st.selectbox('Saved run',list(labels),index=list(labels).index(current) if current in labels else 0)
 run_path=labels[chosen]
 try:
  result=json.loads(run_path.read_text(encoding='utf-8'))
  rows=result['results']
  st.subheader('Results')
  cols=st.columns(4)
  for col,kind in zip(cols,['pass','fail','review','error']): col.metric(kind.title(),sum(r['result']==kind for r in rows))
  assessed=sum(r['result'] in ('pass','fail') for r in rows)
  st.caption(f"Pass rate: {sum(r['result']=='pass' for r in rows)/assessed:.0%} of {assessed} assessed pass/fail cases. Review and error cases are excluded." if assessed else 'Pass rate unavailable: no pass/fail cases.')
  for row in sorted(rows,key=lambda r:{'fail':0,'error':1,'review':2,'pass':3}.get(r['result'],4)):
   with st.expander(f"{row['result'].upper()} · {row['category']} · {row['id']}"):
    st.write('**Check:**',row['criterion'])
    st.write('**Reason:**',row.get('reason',''))
    st.write('**Evidence:**',row.get('evidence',''))
    if row.get('goal_score') is not None:
     st.write('**Judge scores (1–5):**',f"Goal {row['goal_score']} · Facts {row['factual_accuracy_score']} · Politeness {row['politeness_score']} · Length {row['call_length_score']}")
    for check in row.get('checks',[]): st.write(f"**Rule: {check['name']} — {check['status'].upper()}**: {check['detail']}")
    if row.get('tool_events'): st.json(row['tool_events'])
    for msg in row.get('transcript',[]): st.write('**'+msg['role'].title()+':**',msg['content'])
  st.download_button('Download CSV',data=(run_path.parent/'results.csv').read_bytes(),file_name='qa-results.csv',mime='text/csv')
  st.download_button('Download HTML report',data=(run_path.parent/'report.html').read_bytes(),file_name='qa-report.html',mime='text/html')
 except (OSError,ValueError,KeyError) as e: st.error(f'Could not read saved run: {e}')

if len(run_dirs)>=2:
 st.divider()
 st.subheader('Compare runs')
 st.caption('Use the same agent, profile, cases and settings. Changes in prompts should be noted separately. AI judgments and local caller behavior may vary.')
 names=[p.parent.name for p in run_dirs]
 before=st.selectbox('Before',names,index=1,key='before')
 after=st.selectbox('After',names,index=0,key='after')
 try:
  result=compare(labels[before],labels[after])
  if result['warnings']: st.warning('Comparison limitations: ' + '; '.join(result['warnings']))
  st.write(f"{result['common']} scenarios in both runs. {len(result['only_before'])} only before; {len(result['only_after'])} only after.")
  if result['changes']: st.dataframe(pd.DataFrame(result['changes']),hide_index=True,width='stretch')
  else: st.info('No verdict changes among matching scenarios.')
 except (OSError,ValueError,KeyError) as e: st.error(f'Could not compare runs: {e}')
