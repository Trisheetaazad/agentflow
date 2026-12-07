import { RetellWebClient } from './retell-sdk.js';
const $ = s => document.querySelector(s);
let session = '', profile = null, voice = null;
const client = new RetellWebClient();
const setStatus = (selector, text) => { $(selector).textContent = text; };
function access() {
 const mode=$('#key-mode').value;
 return {key_mode:mode,...(mode==='own'?{gemini_key:$('#gemini-key').value,retell_key:$('#retell-key').value}:{})};
}
async function request(action, extra={}) {
 const response=await fetch('/api/workflow',{method:'POST',headers:{'Content-Type':'application/json'},cache:'no-store',body:JSON.stringify({action,...(session?{session}:{}),...(['extract','create','call','qa'].includes(action)?access():{}),...extra})});
 let data; try{data=await response.json()}catch{throw Error('The server returned an invalid response. Please try again.')}
 if(!response.ok) throw Error(data.error||'The request failed.');
 return data;
}
function error(selector, e){setStatus(selector,e.message||'Something went wrong.');}
$('#key-mode').addEventListener('change',()=>{$('#own-keys').hidden=$('#key-mode').value!=='own'});
$('#analyze').addEventListener('click',async()=>{
 const button=$('#analyze'); button.disabled=true; setStatus('#status','Starting a session and reading the website…');
 try {
  if(!session) session=(await request('session')).session;
  const result=await request('extract',{url:$('#website').value}); profile=result.profile;
  $('#profile-name').value=profile.name||''; $('#profile-summary').value=profile.summary||''; $('#profile-services').value=(profile.services||[]).join('\n'); $('#profile-hours').value=profile.hours||''; $('#profile-phone').value=profile.phone||'';
  $('#review-section').hidden=false; setStatus('#status','Website analyzed. Review the details below.');
 }catch(e){error('#status',e)}finally{button.disabled=false}
});
$('#create').addEventListener('click',async()=>{
 const button=$('#create'); button.disabled=true; setStatus('#create-status','Reviewing and creating your demo agent…');
 try{
  if(!$('#confirm').checked) throw Error('Please review the information and confirm permission first.');
  profile={...profile,name:$('#profile-name').value,summary:$('#profile-summary').value,services:$('#profile-services').value.split('\n').map(x=>x.trim()).filter(Boolean),hours:$('#profile-hours').value,phone:$('#profile-phone').value};
  await request('review',{confirmed:true,profile}); const created=await request('create');
  $('#agent-section').hidden=false; $('#booking-section').hidden=false; $('#review-section').hidden=true; $('#analyze').disabled=true;
  $('#run-qa').disabled=false; $('#qa-prerequisite').hidden=true;
  setStatus('#agent-status',`Your agent is ready (${created.agent_id}). Agents remain in the Retell account until deleted there.`); await refresh();
 }catch(e){error('#create-status',e)}finally{button.disabled=false}
});
client.on('call_started',()=>{voice=true;$('#stop').disabled=false;setStatus('#agent-status','Call connected. Use fictional details only.');});
client.on('call_ended',()=>{voice=null;$('#call').disabled=false;$('#stop').disabled=true;setStatus('#agent-status','Call ended. Refresh appointments to see any simulated bookings.');refresh().catch(()=>{});});
client.on('error',()=>{voice=null;$('#call').disabled=false;$('#stop').disabled=true;setStatus('#agent-status','Could not connect the call. Check microphone access and your provider account.');});
$('#call').addEventListener('click',async()=>{
 $('#call').disabled=true;setStatus('#agent-status','Starting call. Allow microphone access when prompted…');
 try{const data=await request('call');await client.startCall({accessToken:data.access_token});}
 catch(e){$('#call').disabled=false;error('#agent-status',e)}
});
$('#stop').addEventListener('click',()=>{if(voice) client.stopCall();});
function node(tag,text){const e=document.createElement(tag);e.textContent=text;return e}
$('#run-qa').addEventListener('click',async()=>{
 const button=$('#run-qa');button.disabled=true;setStatus('#qa-status','Running three text scenarios…');
 try{const root=$('#qa-results');root.replaceChildren(node('p','Text-only automated test; review answers and source facts manually.'));for (const caseId of ['services','unknown','booking']) { const data=await request('qa',{case_id:caseId}); data.results.forEach(row=>{const card=node('article','');card.append(node('strong',`${row.id}: ${row.result.toUpperCase()}`),node('p',`Question: ${row.question}`));if(row.answer)card.append(node('p',`Agent: ${row.answer}`));card.append(node('p',row.reason));root.append(card)}); } setStatus('#qa-status','QA complete. Review the results below.');}catch(e){error('#qa-status',e)}finally{button.disabled=false}
});
async function refresh(){
 const data=await request('state'); const root=$('#bookings');root.replaceChildren();
 if(!data.appointments.length){root.append(node('p','No simulated appointments yet.'));return}
 data.appointments.forEach(a=>{const card=node('article','');card.append(node('strong',`${a.name} · ${new Date(a.start).toLocaleString()}`),node('p',`Status: ${a.status}`),node('p',a.reminders.length?'Simulated reminder times: '+a.reminders.map(t=>new Date(t).toLocaleString()).join(' · '):'No pending simulated reminders.'));
 for(const [label,code] of [['Confirm','C'],['Request reschedule','R'],['Cancel','X'],['Stop reminders','STOP']]){const b=node('button',label);b.type='button';b.addEventListener('click',async()=>{try{await request('reply',{id:a.id,reply:code});await refresh()}catch(e){error('#agent-status',e)}});card.append(b)}root.append(card)});
}
$('#refresh').addEventListener('click',()=>refresh().catch(e=>error('#agent-status',e)));
$('#builder-revenue').addEventListener('click',async()=>{try{const r=await request('revenue',{value:$('#value').value});const m=new Intl.NumberFormat('en-US',{style:'currency',currency:'USD'});setStatus('#revenue-result',`${r.counts.booked+r.counts.confirmed} active simulated appointments × ${m.format(r.average_value)} = ${m.format(r.simulated_active_value)} estimated value.`)}catch(e){error('#revenue-result',e)}});
