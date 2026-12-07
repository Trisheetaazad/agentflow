'use strict';
const bookings = [];
const optedOut = new Set();
const views = document.querySelectorAll('.view');
function showView(id) { if (![...views].some(view => view.id === id)) return; views.forEach(view => view.hidden = view.id !== id); document.querySelectorAll('.sidebar nav button').forEach(button => button.setAttribute('aria-pressed', String(button.dataset.view === id))); }
function selectedView() { return new URLSearchParams(location.hash.slice(1)).get('view') || location.hash.slice(1); }
function navigateToView(id) { if (![...views].some(view => view.id === id)) return; history.pushState({view:id}, '', `#view=${encodeURIComponent(id)}`); showView(id); }
document.querySelectorAll('.sidebar nav button').forEach(button => button.addEventListener('click', () => navigateToView(button.dataset.view)));
document.querySelectorAll('[data-open-view]').forEach(button => button.addEventListener('click', () => navigateToView(button.dataset.openView)));
const requestedView = selectedView();
const initialView = [...views].some(view => view.id === requestedView) ? requestedView : 'booking';
showView(initialView);
if (location.hash && location.hash !== `#view=${initialView}`) history.replaceState({view:initialView}, '', `#view=${initialView}`);
window.addEventListener('popstate', () => { const id = selectedView(); showView([...views].some(view => view.id === id) ? id : 'booking'); });
const book = document.querySelector('#book');
const inputTime = book.elements.time;
const tomorrow = new Date(Date.now() + 2 * 86400000);
inputTime.value = new Date(tomorrow.getTime() - tomorrow.getTimezoneOffset() * 60000).toISOString().slice(0,16);
function element(tag, text) { const el = document.createElement(tag); el.textContent = text; return el; }
function render() {
 const list = document.querySelector('#appointments'); const reminders = document.querySelector('#reminder-list'); list.replaceChildren(); reminders.replaceChildren();
 if (!bookings.length) { list.append(element('p','No appointments yet.')); reminders.append(element('p','No appointments yet.')); return; }
 bookings.forEach((a, index) => {
  const card = document.createElement('article'); card.append(element('strong', `${a.name} · ${new Date(a.start).toLocaleString()}`), element('p', `Call ID: ${a.call} · Phone: ${a.phone} · Status: ${a.status}`), element('small', `CRM lead: ${a.name}, ${a.phone}`)); list.append(card);
  const row = document.createElement('article'); row.append(element('strong', `${a.name} · ${new Date(a.start).toLocaleString()}`), element('p', `Status: ${a.status}${optedOut.has(a.phone) ? ' · opted out' : ''}`));
  const pending = a.reminders.filter(time => time > Date.now()); row.append(element('p', pending.length ? `Simulated reminders: ${pending.map(t => new Date(t).toLocaleString()).join(' · ')}` : 'No upcoming simulated reminders.'));
  for (const [label, action] of [['Confirm','confirmed'],['Request reschedule','reschedule requested'],['Cancel','cancelled'],['STOP','opted out']]) {
   const b = element('button',label); b.type='button'; b.addEventListener('click', () => {
    if (action === 'opted out') { optedOut.add(a.phone); bookings.filter(item => item.phone === a.phone).forEach(item => item.reminders=[]); }
    else if (['booked','confirmed'].includes(a.status)) { a.status=action; if (action !== 'confirmed') a.reminders=[]; }
    render();
   }); row.append(b);
  } reminders.append(row);
 });
}
book.addEventListener('submit', event => { event.preventDefault(); const data=Object.fromEntries(new FormData(book)); const message=document.querySelector('#booking-message'); const call=data.call.trim(), name=data.name.trim(), phone=data.phone.replace(/\D/g,''); const start=new Date(data.time).getTime();
 const error = (!call || !name || phone.length < 7 || phone.length > 15) ? 'Enter a call ID, name and fictional phone number (7–15 digits).' : !Number.isFinite(start) || start <= Date.now() ? 'Choose a future appointment time.' : '';
 if (error) { message.textContent=error; message.className='error'; return; }
 const prior=bookings.find(a=>a.call===call); if (prior) { const same=prior.name===name && prior.phone===phone && prior.start===start; message.textContent=same ? 'This booking already exists.' : 'This call ID was already used for different details.'; message.className=same?'':'error'; return; }
 if (bookings.some(a=>a.status!=='cancelled' && start<a.start+1800000 && a.start<start+1800000)) { message.textContent='This time overlaps an existing appointment.'; message.className='error'; return; }
 bookings.push({call,name,phone,start,status:'booked',reminders:optedOut.has(phone)?[]:[24,2,1].map(hours=>start-hours*3600000).filter(t=>t>Date.now())}); message.textContent='Simulated appointment and lead saved for this session.'; message.className=''; render();
});
const calc=document.querySelector('#calculate'); const money=new Intl.NumberFormat('en-US',{style:'currency',currency:'USD'}); function calculate(){ if(!calc.reportValidity()) return; const v=Object.fromEntries(new FormData(calc)); const missed=Number(v.calls)*(1-Number(v.answer)/100)*Number(v.rate)/100*Number(v.value); const loss=Number(v.bookings)*Number(v.noShow)/100*Number(v.value); document.querySelector('#results').textContent=`Missed-call opportunity: ${money.format(missed)}/month (${money.format(missed*12)}/year). No-show value: ${money.format(loss)}/month (${money.format(loss*12)}/year).`; } calc.addEventListener('submit',e=>{e.preventDefault();calculate()}); document.querySelector('#print').addEventListener('click',()=>window.print()); calculate(); render();

// The widget uses a public key; optional reCAPTCHA can be added later.
// These values are public by design; never put a secret API key here.
const voice = window.AGENTFLOW_VOICE;
if (voice && voice.publicKey && voice.agentId) {
 const widget = document.createElement('script');
 widget.id = 'retell-widget'; widget.type = 'module';
 widget.src = 'https://dashboard.retellai.com/retell-widget-v2.js';
 widget.dataset.voicePublicKey = voice.publicKey; widget.dataset.voiceAgentId = voice.agentId;
 if (voice.recaptchaSiteKey) widget.dataset.recaptchaKey = voice.recaptchaSiteKey;
 widget.dataset.title = 'Voice agent demo';
 widget.dataset.fabText = 'Try voice demo';
 widget.onerror = () => { document.querySelector('#voice-status').textContent = 'Voice demo could not load. Please try again later.'; };
 document.head.append(widget);
 document.querySelector('#voice-status').textContent = 'Use the voice button to start a conversation. This is a demo, not a real booking service.';
}
