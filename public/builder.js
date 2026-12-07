import { RetellWebClient } from './retell-sdk.js';

const $ = selector => document.querySelector(selector);
const SESSION_KEY = 'agentflow-workspace-session';
const client = new RetellWebClient();
let session = sessionStorage.getItem(SESSION_KEY) || '';
let profile = null;
let voice = null;
let isPortfolioAgent = false;
let bookingEmailReady = false;
let agentReady = false;

const setStatus = (selector, text) => { $(selector).textContent = text; };

function access() {
 const mode = $('#key-mode').value;
 return {key_mode: mode, ...(mode === 'own' ? {gemini_key: $('#gemini-key').value, retell_key: $('#retell-key').value} : {})};
}

async function request(action, extra = {}) {
 const response = await fetch('/api/workflow', {
  method: 'POST',
  headers: {'Content-Type': 'application/json'},
  cache: 'no-store',
  body: JSON.stringify({
   action,
   ...(session ? {session} : {}),
   ...(['extract', 'create', 'call', 'qa'].includes(action) ? access() : {}),
   ...extra
  })
 });
 let data;
 try { data = await response.json(); }
 catch { throw Error('The server returned an invalid response. Please try again.'); }
 if (!response.ok) {
  const failure = Error(data.error || 'The request failed.');
  failure.status = response.status;
  throw failure;
 }
 return data;
}

async function ensureSession() {
 if (session) return;
 const data = await request('session');
 session = data.session;
 sessionStorage.setItem(SESSION_KEY, session);
 $('#new-session').hidden = false;
}

function error(selector, failure) {
 setStatus(selector, failure.message || 'Something went wrong.');
}

function node(tag, text) {
 const element = document.createElement(tag);
 element.textContent = text;
 return element;
}

function updateProfileForm(value) {
 if (!value) return;
 profile = value;
 $('#website').value = value.source_url || $('#website').value;
 $('#profile-name').value = value.name || '';
 $('#profile-summary').value = value.summary || '';
 $('#profile-services').value = (value.services || []).join('\n');
 $('#profile-hours').value = value.hours || '';
 $('#profile-phone').value = value.phone || '';
}

function setDefaultTime() {
 const date = new Date(Date.now() + 2 * 86400000);
 date.setMinutes(date.getMinutes() - date.getTimezoneOffset());
 $('#book').elements.time.value = date.toISOString().slice(0, 16);
}

function applyState(data) {
 profile = data.profile || null;
 isPortfolioAgent = Boolean(data.is_portfolio_agent);
 bookingEmailReady = Boolean(data.booking_email_ready);
 agentReady = Boolean(data.agent_ready);

 if (profile) updateProfileForm(profile);
 $('#agent-section').hidden = !agentReady;
 $('#booking-section').hidden = !agentReady;
 $('#book').hidden = !agentReady;
 $('#booking-prerequisite').hidden = agentReady;
 $('#appointments-panel').hidden = !agentReady;
 $('#run-qa').disabled = !agentReady;
 $('#qa-prerequisite').hidden = agentReady;
 $('#analyze').disabled = agentReady;
 $('#new-session').hidden = !session;
 $('#review-section').hidden = !profile || agentReady;

 const bookingDescription = isPortfolioAgent
  ? 'Review portfolio consultation requests submitted by your website agent.'
  : 'Review appointments created by your website-based agent.';
 $('#booking-description').textContent = agentReady ? bookingDescription : 'Create an agent in Website to Voice to enable its appointment workflow.';

 const bookingNote = !agentReady
  ? 'Create an agent in Website to Voice to enable bookings or consultation requests.'
  : isPortfolioAgent
  ? bookingEmailReady
   ? 'Portfolio consultation requests are emailed to Trisheeta only after caller consent. Emails are requests, not confirmed appointments; availability is confirmed separately.'
   : 'Portfolio email notifications are not configured. The portfolio agent cannot be created until Gmail OAuth is configured on the server.'
  : 'Bookings for this agent are simulations. No real appointment or message is created.';
 $('#booking-note').textContent = bookingNote;
 $('#booking-form-title').textContent = isPortfolioAgent ? 'Request a consultation' : 'New simulated appointment';
 $('#booking-form-description').textContent = isPortfolioAgent
  ? 'Choose a requested time in your local timezone. This does not reserve a calendar slot.'
  : 'Enter fictional caller details and choose a future appointment time.';
 $('#booking-name-label').textContent = isPortfolioAgent ? 'Visitor name' : 'Caller name';
 $('#booking-phone-label').textContent = isPortfolioAgent ? 'Visitor phone number' : 'Fictional phone';
 $('#booking-time-label').textContent = isPortfolioAgent ? 'Requested time (your local timezone)' : 'Appointment time';
 if (isPortfolioAgent) {
  if ($('#book').elements.name.value === 'Demo Caller') $('#book').elements.name.value = '';
  if ($('#book').elements.phone.value === '555-0100') $('#book').elements.phone.value = '';
 }
 $('#book-submit').innerHTML = isPortfolioAgent
  ? 'Send consultation request <span aria-hidden="true">↗</span>'
  : 'Create simulated appointment <span aria-hidden="true">↗</span>';
 $('#booking-consent-row').hidden = !isPortfolioAgent;
 $('#booking-consent').required = isPortfolioAgent;
 $('#appointments-panel h3').textContent = isPortfolioAgent ? 'Consultation requests' : 'Appointments & leads';
 $('#agent-revenue-title').textContent = isPortfolioAgent ? 'Portfolio request estimate' : 'Agent booking estimate';
 $('#builder-revenue-heading').textContent = isPortfolioAgent ? 'Portfolio request estimate' : 'Revenue from this agent';
 $('#builder-revenue-value-label').textContent = isPortfolioAgent ? 'Estimated value per consultation ($)' : 'Average appointment value ($)';
 $('#builder-revenue').textContent = isPortfolioAgent ? 'Estimate request value' : 'Calculate simulated value';
 $('#builder-revenue-note').textContent = isPortfolioAgent
  ? 'Estimated value of open or owner-confirmed consultation requests; not measured revenue or guaranteed sales.'
  : 'Estimated value of active simulated appointments, not measured revenue or guaranteed recovery.';
 $('#appointments-panel .panel-heading p').textContent = isPortfolioAgent
  ? 'Email delivery and confirmation status for this portfolio agent.'
  : 'Simulated records for this website-based agent.';

 const badge = $('#booking .badge');
 badge.lastChild.textContent = !agentReady ? ' AGENT REQUIRED' : isPortfolioAgent ? ' REQUESTS' : ' SIMULATION';
 $('#reminders .section-heading p').textContent = isPortfolioAgent
  ? 'Track owner-confirmed requests and simulated reminder responses.'
  : 'Explore how reminder responses change an appointment.';
 $('#agent-safety-note').textContent = isPortfolioAgent
  ? 'Tell callers their details are emailed only after consent; do not claim a calendar booking. QA uses fictional information only.'
  : 'Use fictional details only. Voice calls and QA use the selected API account.';
 if (agentReady && !$('#agent-status').textContent) {
  setStatus('#agent-status', 'Agent restored for this browser session. Re-enter your API keys to place calls or run QA.');
 }
}

function emailStateLabel(status) {
 return ({
  pending: 'Email pending',
  sending: 'Email sending',
  sent: 'Request emailed',
  failed: 'Email failed'
 })[status] || '';
}

async function replyToAppointment(appointmentId, reply) {
 try {
  await request('reply', {id: appointmentId, reply});
  await refresh();
 } catch (failure) {
  error('#agent-status', failure);
 }
}

async function retryEmail(appointmentId, target) {
 try {
  const result = await request('retry_email', {id: appointmentId});
  setStatus(target, result.email_status === 'sent' ? 'Consultation request emailed.' : 'Email is still processing.');
  await refresh();
 } catch (failure) {
  error(target, failure);
  await refresh().catch(refreshFailure => error(target, refreshFailure));
 }
}

function appointmentCard(appointment) {
 const card = node('article', '');
 const start = new Date(appointment.start);
 const date = Number.isNaN(start.getTime()) ? appointment.start : start.toLocaleString();
 const title = node('strong', `${appointment.name} · ${date}`);
 const status = appointment.status === 'pending_confirmation'
  ? 'Pending owner confirmation'
  : appointment.status === 'confirmed' && isPortfolioAgent
   ? 'Marked confirmed after manual email follow-up'
   : appointment.status;
 card.append(title, node('p', `Status: ${status}`));

 if (isPortfolioAgent) {
  const emailStatus = emailStateLabel(appointment.email_status);
  if (emailStatus) card.append(node('p', emailStatus));
 }
 if (appointment.reminders?.length) {
  card.append(node('p', `Simulated reminder times: ${appointment.reminders.map(value => new Date(value).toLocaleString()).join(' · ')}`));
 } else {
  card.append(node('p', isPortfolioAgent
   ? 'No reminder messages are sent. Confirmed appointments can use simulated reminder controls.'
   : 'No pending simulated reminders.'));
 }

 const attemptedAt = Date.parse(appointment.email_attempted_at || '');
 const staleSending = appointment.email_status === 'sending'
  && (!Number.isFinite(attemptedAt) || Date.now() - attemptedAt >= 5 * 60 * 1000);
 if (isPortfolioAgent && (['failed', 'pending'].includes(appointment.email_status) || staleSending)) {
  const retry = node('button', staleSending ? 'Retry stalled email' : 'Retry email');
  retry.type = 'button';
  retry.addEventListener('click', () => retryEmail(appointment.id, '#booking-message'));
  card.append(retry);
 }

 if (appointment.status === 'pending_confirmation') {
  if (!isPortfolioAgent || appointment.email_status === 'sent') {
   const confirm = node('button', isPortfolioAgent ? 'Mark confirmed' : 'Confirm');
   confirm.type = 'button';
   confirm.addEventListener('click', () => replyToAppointment(appointment.id, 'C'));
   card.append(confirm);
  }
  const cancel = node('button', isPortfolioAgent ? 'Cancel request' : 'Cancel');
  cancel.type = 'button';
  cancel.addEventListener('click', () => replyToAppointment(appointment.id, 'X'));
  card.append(cancel);
 } else if (['booked', 'confirmed'].includes(appointment.status)) {
  for (const [label, value] of [
   ['Request reschedule', 'R'],
   ['Cancel', 'X'],
   ['Stop simulated reminders', 'STOP']
  ]) {
   const button = node('button', label);
   button.type = 'button';
   button.addEventListener('click', () => replyToAppointment(appointment.id, value));
   card.append(button);
  }
 }
 return card;
}

function renderAppointments(appointments) {
 for (const selector of ['#appointments', '#reminder-list', '#bookings']) {
  const root = $(selector);
  root.replaceChildren();
  if (!appointments.length) {
   root.append(node('p', 'No requests or appointments yet.'));
   continue;
  }
  appointments.forEach(appointment => root.append(appointmentCard(appointment)));
 }
 const pending = appointments.filter(item => item.status === 'pending_confirmation').length;
 const confirmed = appointments.filter(item => item.status === 'confirmed').length;
 const active = pending + confirmed + appointments.filter(item => item.status === 'booked').length;
 $('#agent-request-count').textContent = isPortfolioAgent
  ? `${pending} awaiting owner confirmation · ${confirmed} marked confirmed`
  : `${active} active simulated appointments`;
}

async function refresh() {
 await ensureSession();
 const data = await request('state');
 applyState(data);
 renderAppointments(data.appointments || []);
 return data;
}

function portfolioWebsiteFromQuery() {
 const value = new URLSearchParams(location.search).get('website');
 if (value && !$('#website').value) $('#website').value = value;
}

$('#key-mode').addEventListener('change', () => { $('#own-keys').hidden = $('#key-mode').value !== 'own'; });
portfolioWebsiteFromQuery();

$('#new-session').addEventListener('click', () => {
 if (!window.confirm('Start a new workspace? The current agent remains in Retell and will not be deleted.')) return;
 sessionStorage.removeItem(SESSION_KEY);
 session = '';
 location.reload();
});

$('#analyze').addEventListener('click', async () => {
 const button = $('#analyze');
 button.disabled = true;
 setStatus('#status', 'Starting a session and reading the website…');
 try {
  await ensureSession();
  const result = await request('extract', {url: $('#website').value});
  updateProfileForm(result.profile);
  $('#review-section').hidden = false;
  setStatus('#status', 'Website analyzed. Review the details below.');
 } catch (failure) {
  error('#status', failure);
 } finally {
  button.disabled = agentReady;
 }
});

$('#create').addEventListener('click', async () => {
 const button = $('#create');
 button.disabled = true;
 setStatus('#create-status', 'Reviewing and creating your agent…');
 try {
  if (!$('#confirm').checked) throw Error('Please review the information and confirm permission first.');
  profile = {
   ...profile,
   name: $('#profile-name').value,
   summary: $('#profile-summary').value,
   services: $('#profile-services').value.split('\n').map(value => value.trim()).filter(Boolean),
   hours: $('#profile-hours').value,
   phone: $('#profile-phone').value
  };
  await request('review', {confirmed: true, profile});
  const created = await request('create');
  setStatus('#agent-status', `Your agent is ready (${created.agent_id}). Agents remain in the Retell account until deleted there.`);
  await refresh();
 } catch (failure) {
  error('#create-status', failure);
 } finally {
  button.disabled = false;
 }
});

client.on('call_started', () => {
 voice = true;
 $('#stop').disabled = false;
 setStatus('#agent-status', 'Call connected. Use fictional details only.');
});
client.on('call_ended', () => {
 voice = null;
 $('#call').disabled = false;
 $('#stop').disabled = true;
 setStatus('#agent-status', 'Call ended. Refresh appointments to see any requests.');
 refresh().catch(failure => error('#agent-status', failure));
});
client.on('error', () => {
 voice = null;
 $('#call').disabled = false;
 $('#stop').disabled = true;
 setStatus('#agent-status', 'Could not connect the call. Check microphone access and your provider account.');
});

$('#call').addEventListener('click', async () => {
 $('#call').disabled = true;
 setStatus('#agent-status', 'Starting call. Allow microphone access when prompted…');
 try {
  const data = await request('call');
  await client.startCall({accessToken: data.access_token});
 } catch (failure) {
  $('#call').disabled = false;
  error('#agent-status', failure);
 }
});
$('#stop').addEventListener('click', () => { if (voice) client.stopCall(); });

$('#run-qa').addEventListener('click', async () => {
 const button = $('#run-qa');
 button.disabled = true;
 setStatus('#qa-status', 'Running three text scenarios…');
 try {
  const root = $('#qa-results');
  root.replaceChildren(node('p', 'Text-only automated test; review answers and source facts manually.'));
  for (const caseId of ['services', 'unknown', 'booking']) {
   const data = await request('qa', {case_id: caseId});
   data.results.forEach(row => {
    const card = node('article', '');
    card.append(node('strong', `${row.id}: ${row.result.toUpperCase()}`), node('p', `Question: ${row.question}`));
    if (row.answer) card.append(node('p', `Agent: ${row.answer}`));
    card.append(node('p', row.reason));
    root.append(card);
   });
  }
  setStatus('#qa-status', 'QA complete. Review the results below.');
 } catch (failure) {
  error('#qa-status', failure);
 } finally {
  button.disabled = !agentReady;
 }
});

$('#book').addEventListener('submit', async event => {
 event.preventDefault();
 const message = $('#booking-message');
 try {
  if (isPortfolioAgent && !$('#booking-consent').checked) {
   throw Error('Consent is required before emailing this consultation request.');
  }
  const form = Object.fromEntries(new FormData($('#book')));
  const requestedTime = new Date(form.time);
  if (!Number.isFinite(requestedTime.getTime())) throw Error('Choose a valid requested time.');
  const payload = {
   name: form.name,
   phone: form.phone,
   start: requestedTime.toISOString(),
   call_id: crypto.randomUUID ? crypto.randomUUID() : `${Date.now()}-${Math.random().toString(36).slice(2)}`,
   ...(isPortfolioAgent ? {consent: true} : {})
  };
  const result = await request('book', payload);
  setStatus('#booking-message', isPortfolioAgent
   ? 'Consultation request emailed. This is not a confirmed appointment; Trisheeta must confirm availability.'
   : 'Simulated appointment saved. No real appointment or message was created.');
  $('#booking-message').className = '';
  $('#book').elements.name.value = '';
  $('#book').elements.phone.value = '';
  $('#booking-consent').checked = false;
  setDefaultTime();
  await refresh();
  if (result.email_status === 'sent') setStatus('#booking-message', 'Consultation request emailed. This is not a confirmed appointment; Trisheeta must confirm availability.');
 } catch (failure) {
  error('#booking-message', failure);
  $('#booking-message').className = 'error';
  if (isPortfolioAgent) {
   await refresh().catch(refreshFailure => error('#agent-status', refreshFailure));
  }
 }
});
setDefaultTime();

$('#refresh').addEventListener('click', () => refresh().catch(failure => error('#agent-status', failure)));

function calculateAgentValue(target) {
 const value = Number($('#value').value);
 if (!Number.isFinite(value) || value < 0) {
  setStatus(target, 'Enter a valid non-negative appointment value.');
  return;
 }
 request('revenue', {value}).then(data => {
  const counts = data.counts;
  const count = isPortfolioAgent
   ? counts.pending_confirmation + counts.confirmed
   : counts.booked + counts.confirmed;
  const money = new Intl.NumberFormat('en-US', {style: 'currency', currency: 'USD'});
  const label = isPortfolioAgent ? 'open or confirmed consultation requests' : 'active simulated appointments';
  setStatus(target, `${count} ${label} × ${money.format(value)} = ${money.format(count * value)} estimated value. This is not measured revenue.`);
 }).catch(failure => error(target, failure));
}

$('#builder-revenue').addEventListener('click', () => calculateAgentValue('#revenue-result'));
$('#agent-revenue-calculate').addEventListener('click', async () => {
 try {
  const value = Number($('#agent-revenue-value').value);
  if (!Number.isFinite(value) || value < 0) throw Error('Enter a valid non-negative consultation value.');
  const data = await request('revenue', {value});
  const count = isPortfolioAgent
   ? data.counts.pending_confirmation + data.counts.confirmed
   : data.counts.booked + data.counts.confirmed;
  const money = new Intl.NumberFormat('en-US', {style: 'currency', currency: 'USD'});
  const label = isPortfolioAgent ? 'open or confirmed requests' : 'active simulated appointments';
  setStatus('#agent-revenue-result', `${count} ${label} × ${money.format(value)} = ${money.format(count * value)} estimated value. Requests are not guaranteed sales.`);
  $('#agent-request-count').textContent = isPortfolioAgent
   ? `${data.counts.pending_confirmation} awaiting owner confirmation · ${data.counts.confirmed} marked confirmed`
   : `${count} active simulated appointments`;
 } catch (failure) {
  error('#agent-revenue-result', failure);
 }
});

window.addEventListener('agentflow:view-changed', event => {
 if (['booking', 'reminders', 'revenue'].includes(event.detail.view) && session) {
  refresh().catch(failure => error('#agent-status', failure));
 }
});

if (session) {
 refresh().catch(failure => {
  if (failure.status === 400) {
   sessionStorage.removeItem(SESSION_KEY);
   session = '';
   setStatus('#status', 'This saved workspace has expired. Enter your API keys and create a new agent.');
  } else {
   error('#status', failure);
  }
 });
}
