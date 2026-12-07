"""Authenticated per-session simulated booking callback for a Retell custom tool."""
from http.server import BaseHTTPRequestHandler
import hashlib
import hmac
import json
from workflow.store import Store, StorageUnavailable
from workflow import booking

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
            with store.locked_key(key) as state:
                if not hmac.compare_digest(state.get('hook_token',''),hook) or not hmac.compare_digest(state.get('agent_id',''),str(call.get('agent_id',''))):
                    return self.respond(401,{'error':'Invalid demo authorization.'})
                # Only demo data is stored; call IDs make retries idempotent.
                item=booking.appointment(args.get('name',''),args.get('phone',''),args.get('start',''),call.get('call_id',''))
                saved=booking.add(state,item)
            return self.respond(200,{'status':'simulated booking created','appointment_id':saved['id'],'start':saved['start'],'notice':'Demo only. No real appointment or message was created.'})
        except StorageUnavailable: return self.respond(503,{'error':'Demo storage is unavailable.'})
        except (ValueError,TypeError,KeyError) as exc: return self.respond(400,{'error':str(exc)[:200]})
        except Exception: return self.respond(500,{'error':'Could not create simulated booking.'})
