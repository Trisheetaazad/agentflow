"""Validation and state transitions for booking requests and simulated reminders."""
from datetime import datetime, timedelta, timezone
import math
import re
import secrets

class BookingError(ValueError):
    pass

def appointment(name, phone, start, call_id, now=None):
    name = str(name).strip()[:100]
    phone = re.sub(r'\D', '', str(phone))
    call_id = str(call_id).strip()[:100]
    if not name or not call_id or not 7 <= len(phone) <= 15:
        raise BookingError('Enter a name, phone number and call ID.')
    try:
        start = datetime.fromisoformat(str(start).replace('Z','+00:00'))
    except ValueError as exc:
        raise BookingError('Enter a valid appointment time including a timezone.') from exc
    if start.tzinfo is None or start.utcoffset() is None:
        raise BookingError('Appointment time must include a timezone.')
    now = now or datetime.now(timezone.utc)
    start = start.astimezone(timezone.utc)
    if start <= now or start > now + timedelta(days=365):
        raise BookingError('Choose a future appointment within one year.')
    return {'id':secrets.token_urlsafe(12), 'name':name, 'phone':phone, 'call_id':call_id, 'start':start.isoformat(), 'status':'booked', 'reminders':[(start-timedelta(hours=h)).isoformat() for h in (24,2,1) if start-timedelta(hours=h)>now]}

def add(state, item):
    for old in state['appointments']:
        if old['call_id'] == item['call_id']:
            if (old['name'],old['phone'],old['start']) == (item['name'],item['phone'],item['start']):
                return old
            raise BookingError('Call ID already used for different details.')
        old_start=datetime.fromisoformat(old['start'])
        start=datetime.fromisoformat(item['start'])
        if old['status'] not in ('cancelled', 'pending_confirmation') and item['status'] != 'pending_confirmation' and start < old_start + timedelta(minutes=30) and old_start < start + timedelta(minutes=30):
            raise BookingError('That time overlaps another simulated appointment.')
    if item['phone'] in state.get('opt_outs',[]): item['reminders']=[]
    state['appointments'].append(item)
    return item

def reply(state, appointment_id, response):
    item=next((a for a in state['appointments'] if a['id']==appointment_id), None)
    if not item: raise BookingError('Appointment not found.')
    response=str(response).strip().lower()
    if response=='stop':
        if item['phone'] not in state['opt_outs']: state['opt_outs'].append(item['phone'])
        for a in state['appointments']:
            if a['phone']==item['phone']: a['reminders']=[]
        return 'opted out'
    choices={'c':'confirmed','yes':'confirmed','r':'reschedule requested','x':'cancelled','cancel':'cancelled'}
    if response not in choices: raise BookingError('Use C, R, X or STOP.')
    if item['status'] not in ('booked','confirmed','pending_confirmation'): raise BookingError('This appointment cannot accept a reply.')
    item['status']=choices[response]
    if item['status']!='confirmed':
        item['reminders']=[]
    elif response in ('c','yes'):
        start=datetime.fromisoformat(item['start'])
        now=datetime.now(timezone.utc)
        item['reminders']=[(start-timedelta(hours=h)).isoformat() for h in (24,2,1) if start-timedelta(hours=h)>now]
    return item['status']

def revenue(state, value):
    value=float(value)
    if not math.isfinite(value) or value<0 or value>1e9: raise ValueError('Enter a valid non-negative value.')
    counts={s:sum(a['status']==s for a in state['appointments']) for s in ('booked','pending_confirmation','confirmed','cancelled','reschedule requested')}
    active_count=counts['booked']+counts['pending_confirmation']+counts['confirmed']
    return {'counts':counts, 'simulated_active_value':(counts['booked']+counts['confirmed'])*value, 'estimated_request_value':active_count*value, 'average_value':value}
