'use strict';
const views = document.querySelectorAll('.view');
function showView(id) { if (![...views].some(view => view.id === id)) return; views.forEach(view => view.hidden = view.id !== id); document.querySelectorAll('.sidebar nav button').forEach(button => button.setAttribute('aria-pressed', String(button.dataset.view === id))); }
function selectedView() { return new URLSearchParams(location.hash.slice(1)).get('view') || location.hash.slice(1); }
function navigateToView(id) { if (![...views].some(view => view.id === id)) return; history.pushState({view:id}, '', `#view=${encodeURIComponent(id)}`); showView(id); window.dispatchEvent(new CustomEvent('agentflow:view-changed', {detail:{view:id}})); }
document.querySelectorAll('.sidebar nav button').forEach(button => button.addEventListener('click', () => navigateToView(button.dataset.view)));
document.querySelectorAll('[data-open-view]').forEach(button => button.addEventListener('click', () => navigateToView(button.dataset.openView)));
const requestedView = selectedView();
const initialView = [...views].some(view => view.id === requestedView) ? requestedView : 'builder';
showView(initialView);
if (location.hash && location.hash !== `#view=${initialView}`) history.replaceState({view:initialView}, '', `#view=${initialView}`);
window.addEventListener('popstate', () => { const id = selectedView(); const view = [...views].some(view => view.id === id) ? id : 'builder'; showView(view); window.dispatchEvent(new CustomEvent('agentflow:view-changed', {detail:{view}})); });
const calc=document.querySelector('#calculate'); const money=new Intl.NumberFormat('en-US',{style:'currency',currency:'USD'}); function calculate(){ if(!calc.reportValidity()) return; const v=Object.fromEntries(new FormData(calc)); const missed=Number(v.calls)*(1-Number(v.answer)/100)*Number(v.rate)/100*Number(v.value); const loss=Number(v.bookings)*Number(v.noShow)/100*Number(v.value); document.querySelector('#results').textContent=`Missed-call opportunity: ${money.format(missed)}/month (${money.format(missed*12)}/year). No-show value: ${money.format(loss)}/month (${money.format(loss*12)}/year).`; } calc.addEventListener('submit',e=>{e.preventDefault();calculate()}); document.querySelector('#print').addEventListener('click',()=>window.print()); calculate();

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
 widget.dataset.fabText = 'Try AI voice demo';
 widget.onerror = () => { document.querySelector('#voice-status').textContent = 'Voice demo could not load. Please try again later.'; };
 document.head.append(widget);
 document.querySelector('#voice-status').textContent = 'Use the voice button to start a conversation. This is a demo, not a real booking service.';
}
