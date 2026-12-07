"""Authenticated per-session booking callback for a Retell custom tool."""
from http.server import BaseHTTPRequestHandler
import hashlib
import hmac
import json
from workflow.booking_email import (
    BookingEmailDeliveryError,
    BookingEmailNotConfigured,
    is_portfolio_source,
)
from workflow.store import Store, StorageUnavailable
from workflow import booking
from workflow.booking_requests import notify_owner, register_request

class handler(BaseHTTPRequestHandler):
    def log_message(self,*args): pass
    def respond(self,status,data):
        raw=json.dumps(data,separators=(',',':')).encode(); self.send_response(status); self.send_header('Content-Type','application/json'); self.send_header('Cache-Control','no-store'); self.end_headers(); self.wfile.write(raw)
    def do_POST(self):
        try:
            auth=self.headers.get('Authorization','')
            if not auth.startswith('Bearer ') or not 40 <= len(auth[7:]) <= 128: return self.respond(401,{'error':'Invalid demo authorization.'})
            hook=auth[7:]; store=Store(); key=store.lookup_hook(hook)
            if not key: return self.respond(401,{'error':'Demo session expired.'})
            size=int(self.headers.get('Content-Length','0'))
            if not 0<size<=65536: return self.respond(413,{'error':'Invalid request size.'})
            data=json.loads(self.rfile.read(size)); args=data.get('args',{}); call=data.get('call',{})
            if not isinstance(args,dict) or not isinstance(call,dict): raise ValueError('Invalid booking request.')
            with store.locked_key(key) as state:
                if not hmac.compare_digest(state.get('hook_token',''),hook) or not hmac.compare_digest(state.get('agent_id',''),str(call.get('agent_id',''))):
                    return self.respond(401,{'error':'Invalid demo authorization.'})
                portfolio_request=is_portfolio_source((state.get('profile') or {}).get('source_url',''))
                if portfolio_request and args.get('consent') is not True:
                    return self.respond(400,{'error':'Ask the caller for permission before sending their details by email.'})
                if portfolio_request:
                    store.limit('portfolio_booking',key,5,86400)
                    store.limit('portfolio_booking','global',20,86400)
                item=booking.appointment(args.get('name',''),args.get('phone',''),args.get('start',''),call.get('call_id',''))
                if portfolio_request:
                    item.update(status='pending_confirmation',reminders=[])
                saved=register_request(state,item,notify_owner=portfolio_request)
                appointment_id=saved['id']
            if portfolio_request:
                email_status=notify_owner(store,key,appointment_id)
                if email_status!='sent':
                    return self.respond(503,{'error':'The request is saved, but its email notification is still processing.'})
                return self.respond(200,{'status':'consultation request emailed','appointment_id':appointment_id,'start':saved['start'],'notice':'This is a request, not a confirmed appointment. Trisheeta will contact the caller to confirm availability.'})
            return self.respond(200,{'status':'simulated booking created','appointment_id':saved['id'],'start':saved['start'],'notice':'Demo only. No real appointment or message was created.'})
        except BookingEmailNotConfigured: return self.respond(503,{'error':'The request was saved, but Gmail notifications are not configured.'})
        except BookingEmailDeliveryError: return self.respond(502,{'error':'The request was saved, but Gmail could not send the notification. Please retry it from the workspace.'})
        except StorageUnavailable: return self.respond(503,{'error':'Demo storage is unavailable.'})
        except (ValueError,TypeError,KeyError) as exc: return self.respond(400,{'error':str(exc)[:200]})
        except Exception: return self.respond(500,{'error':'Could not process the booking request.'})
