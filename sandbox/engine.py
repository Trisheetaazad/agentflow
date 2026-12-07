"""Fictional Bloom Dental sandbox. No network or external integrations."""
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo
import math
import re

TZ = ZoneInfo('America/New_York')
SERVICES = {'S001': ('Dental cleaning', 120, 45), 'S002': ('Teeth whitening', 350, 60), 'S003': ('Dental consultation', 50, 30), 'S004': ('Dental X-ray', 80, 20), 'S005': ('Dental filling', None, 45), 'S006': ('Root canal', None, 90), 'S007': ('Dental implants consultation', None, 60)}
MONTHS = [(400,280,120,80,12,4),(450,330,120,95,13,5),(500,400,100,110,10,6),(550,480,70,130,9,7),(600,550,50,150,8,8),(650,620,30,170,7,9)]

class Sandbox:
    def __init__(self, now=None):
        self.now = now or datetime.now(timezone.utc)
        self.appointments = {}; self.keys = {}; self.crm = {}; self.messages = []; self.opted_out = set(); self.waitlist = []
    def book(self, key, customer_id, name, phone, service_id, start, email='', call_id=''):
        if not all(isinstance(x,str) and x.strip() for x in (key,customer_id,name,phone,service_id)): raise ValueError('Missing booking information')
        if not re.fullmatch(r'\+?[0-9][0-9 ()-]{6,20}',phone) or not 7 <= len(re.sub(r'\D','',phone)) <= 15: raise ValueError('Invalid phone')
        if service_id not in SERVICES: raise ValueError('Invalid service')
        if not isinstance(start,datetime) or start.tzinfo is None or start.utcoffset() is None: raise ValueError('Timezone required')
        phone = re.sub(r'\D','',phone); start = start.astimezone(TZ)
        data=(customer_id,name,phone,service_id,start.isoformat(),email,call_id)
        if key in self.keys:
            previous, appt_id = self.keys[key]
            if data != previous: raise ValueError('Idempotency key reused')
            return self.appointments[appt_id]
        if start <= self.now.astimezone(TZ): raise ValueError('Appointment must be in the future')
        service, price, minutes = SERVICES[service_id]; end=start+timedelta(minutes=minutes)
        close = 13 if start.weekday()==5 else 17
        if start.weekday()==6 or start.hour < 9 or end.date()!=start.date() or end.hour*60+end.minute > close*60: raise ValueError('Outside opening hours')
        for a in self.appointments.values():
            if a['status'] != 'cancelled' and start.astimezone(timezone.utc) < a['end'] and a['start'] < end.astimezone(timezone.utc): raise ValueError('SLOT_UNAVAILABLE')
        appt_id=f'APT{len(self.appointments)+1:03d}'
        appointment={'id':appt_id,'customer_id':customer_id,'name':name,'phone':phone,'service_id':service_id,'service':service,'price':price,'start':start.astimezone(timezone.utc),'end':end.astimezone(timezone.utc),'status':'booked','reminders':[]}
        if phone not in self.opted_out:
            appointment['reminders']=[start.astimezone(timezone.utc)-timedelta(hours=h) for h in (24,2,1) if start.astimezone(timezone.utc)-timedelta(hours=h)>self.now]
        self.appointments[appt_id]=appointment; self.keys[key]=(data,appt_id)
        self.crm[customer_id]={'name':name,'phone':phone,'email':email,'service':service,'value':price,'call_id':call_id,'appointment_id':appt_id}
        return appointment
    def reply(self, appointment_id, text):
        a=self.appointments[appointment_id]; reply=text.strip().lower()
        if reply=='stop':
            self.opted_out.add(a['phone'])
            for other in self.appointments.values():
                if other['phone']==a['phone']: other['reminders']=[]
            return 'opted out'
        if a['status'] not in ('booked','confirmed'): raise ValueError('Appointment cannot accept reply')
        if reply in ('c','yes'): a['status']='confirmed'
        elif reply=='r': a['status']='reschedule requested'; a['reminders']=[]
        elif reply in ('x','cancel'): a['status']='cancelled'; a['reminders']=[]
        elif reply in ("can't make it", 'cannot make it'): return 'confirmation required'
        else: return 'clarification required'
        return a['status']
    def offer_waitlist(self, appointment_id):
        a=self.appointments[appointment_id]
        if a['status']!='cancelled': raise ValueError('Slot is not cancelled')
        for w in self.waitlist:
            if w['service_id']==a['service_id'] and w['weekday']==a['start'].astimezone(TZ).weekday() and re.sub(r'\D','',w['phone']) not in self.opted_out:
                self.messages.append({'to':w['phone'],'text':f"Hi {w['name']}! A {a['service']} slot has opened. Reply YES to reserve it.",'appointment_id':appointment_id,'customer_id':w['customer_id']})
                return w
        return None
    def accept_waitlist(self, appointment_id, customer_id):
        if not any(m['appointment_id']==appointment_id and m['customer_id']==customer_id for m in self.messages): raise ValueError('No waitlist offer')
        w=next(w for w in self.waitlist if w['customer_id']==customer_id); a=self.appointments[appointment_id]
        result=self.book('waitlist-'+appointment_id+'-'+customer_id,customer_id,w['name'],w['phone'],a['service_id'],a['start'])
        self.waitlist.remove(w)
        return result

def metrics(rows=MONTHS, average=150):
    if not math.isfinite(average) or average<0: raise ValueError('Invalid value')
    calls,answered,missed,bookings,no_shows,recovered=map(sum,zip(*rows))
    return {'calls':calls,'answered':answered,'missed':missed,'answer_rate':answered/calls if calls else 0,'bookings':bookings,'no_shows':no_shows,'no_show_rate':no_shows/bookings if bookings else 0,'recovered':recovered,'gross_value':bookings*average,'recovered_value':recovered*average}
