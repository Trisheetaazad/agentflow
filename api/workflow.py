"""Vercel HTTP endpoint for the isolated demo. API credentials are never persisted."""
from http.server import BaseHTTPRequestHandler
from urllib.parse import urlsplit
import json
import os
import secrets

from workflow.store import Store, StorageUnavailable
from workflow import booking
from workflow.booking_email import (
    BookingEmailDeliveryError,
    BookingEmailNotConfigured,
    gmail_is_configured,
    is_portfolio_source,
)
from workflow.booking_requests import notify_owner, register_request

MAX_REQUEST=65536

def credentials(payload, provider):
    mode=payload.get('key_mode','own')
    if mode=='own':
        value=payload.get(provider+'_key','')
        if not isinstance(value,str) or not value.strip() or len(value)>512:
            raise ValueError('Enter your '+provider.title()+' API key for this request.')
        return value.strip()
    if mode=='shared' and os.getenv('SHARED_DEMO_ENABLED')=='true':
        value=os.getenv(provider.upper()+'_API_KEY','')
        if value: return value
    raise ValueError('Shared demo access is unavailable; use your own API keys.')

def rate(store, token, action, shared=False):
    limits={'extract':(3,10),'create':(3,5),'qa':(3,10),'call':(3,20)}
    if action not in limits: return
    session_limit, global_limit=limits[action]
    store.limit(action,token,session_limit,86400)
    if shared:
        store.limit('shared-'+action,'global',global_limit,86400)

class handler(BaseHTTPRequestHandler):
    def log_message(self,*args):
        pass
    def respond(self,status,data):
        raw=json.dumps(data,separators=(',',':')).encode()
        self.send_response(status); self.send_header('Content-Type','application/json; charset=utf-8'); self.send_header('Cache-Control','no-store'); self.send_header('X-Content-Type-Options','nosniff'); self.end_headers(); self.wfile.write(raw)
    def do_POST(self):
        stage='request'
        try:
            size=int(self.headers.get('Content-Length','0'))
            if not 0<size<=MAX_REQUEST: return self.respond(413,{'error':'Request is too large or empty.'})
            payload=json.loads(self.rfile.read(size))
            if not isinstance(payload,dict): raise ValueError('Invalid request.')
            action=payload.get('action'); store=Store()
            if action=='session':
                # Fixed global cap prevents anonymous session creation from exhausting storage.
                store.limit('session','global',1000,86400)
                return self.respond(200,{'session':store.create()})
            token=payload.get('session',''); state=store.load(token)
            if action=='state':
                portfolio_agent=is_portfolio_source((state.get('profile') or {}).get('source_url',''))
                return self.respond(200,{'profile':state.get('profile'),'reviewed':bool(state.get('reviewed')),'agent_ready':bool(state.get('agent_id')),'appointments':state['appointments'],'is_portfolio_agent':portfolio_agent,'booking_email_ready':portfolio_agent and gmail_is_configured()})
            if action=='extract':
                from workflow.safe_fetch import read_page
                from workflow.providers import extract_profile
                key=credentials(payload,'gemini'); rate(store,token,action,payload.get('key_mode')=='shared')
                stage='website_read'
                site=read_page(str(payload.get('url','')).strip())
                stage='gemini_extraction'
                profile=extract_profile(site,key)
                stage='session_update'
                with store.locked_session(token) as state:
                    if state.get('agent_id') or state.get('creating'): raise ValueError('Start a new session to build another agent.')
                    state['profile']=profile; state['reviewed']=False
                return self.respond(200,{'profile':profile})
            if action=='review':
                from workflow.providers import Profile
                if payload.get('confirmed') is not True: raise ValueError('Please review the extracted details first.')
                profile=Profile.model_validate(payload.get('profile')).model_dump()
                with store.locked_session(token) as state:
                    if not state.get('profile') or state.get('agent_id') or state.get('creating'): raise ValueError('Analyze a website before reviewing its details.')
                    profile['source_url']=state['profile']['source_url']; state['profile']=profile; state['reviewed']=True
                return self.respond(200,{'reviewed':True})
            if action=='create':
                from workflow.providers import create_agent, discard_created
                key=credentials(payload,'retell'); rate(store,token,action,payload.get('key_mode')=='shared')
                hook_base=os.getenv('PUBLIC_BASE_URL','').rstrip('/')
                # Preview agents must call their own deployment, never the production backend.
                preview_host=os.getenv('VERCEL_URL','') if os.getenv('VERCEL_ENV')=='preview' else ''
                if preview_host and preview_host.endswith('.vercel.app') and '/' not in preview_host:
                    hook_base='https://'+preview_host
                parsed=urlsplit(hook_base)
                if parsed.scheme!='https' or not parsed.hostname or parsed.path or parsed.query or parsed.fragment: raise StorageUnavailable('The booking callback is not configured.')
                hook_token=secrets.token_urlsafe(32)
                with store.locked_session(token) as state:
                    if not state.get('reviewed') or state.get('agent_id') or state.get('creating'): raise ValueError('Review the profile or start a new session.')
                    portfolio_agent=is_portfolio_source((state.get('profile') or {}).get('source_url',''))
                    if portfolio_agent and not gmail_is_configured():
                        raise BookingEmailNotConfigured('Configure server-side Gmail OAuth in Vercel before creating the portfolio agent.')
                    state['creating']=True; state['hook_token']=hook_token; profile=state['profile']
                resources=None
                try:
                    resources=create_agent(profile,key,hook_base+'/api/booking',hook_token)
                    # The callback lookup contains only a hashed session identifier, not provider credentials.
                    store.register_hook(hook_token,token)
                    with store.locked_session(token) as state:
                        state.update(resources); state['creating']=False
                except Exception:
                    if resources: discard_created(resources,key)
                    try:
                        with store.locked_session(token) as state: state['creating']=False
                    except Exception: pass
                    raise
                return self.respond(200,{'created':True,'agent_id':resources['agent_id']})
            if action=='call':
                from workflow.providers import web_call
                if not state.get('agent_id'): raise ValueError('Create an agent first.')
                key=credentials(payload,'retell'); rate(store,token,action,payload.get('key_mode')=='shared')
                return self.respond(200,{'access_token':web_call(state['agent_id'],key)})
            if action=='qa':
                from workflow.providers import run_qa
                if not state.get('agent_id'): raise ValueError('Create an agent first.')
                rk=credentials(payload,'retell'); gk=credentials(payload,'gemini');rate(store,token,action,payload.get('key_mode')=='shared')
                return self.respond(200,{'results':run_qa(state['agent_id'],state['profile'],rk,gk,payload.get('case_id')),'notice':'Text-only automated test; review answers and source facts manually.'})
            if action=='book':
                if not state.get('agent_id'): raise ValueError('Create an agent first.')
                portfolio_agent=is_portfolio_source((state.get('profile') or {}).get('source_url',''))
                if portfolio_agent and payload.get('consent') is not True:
                    raise ValueError('Consent is required before emailing the consultation request.')
                store.limit('booking_request',token,10,86400)
                if portfolio_agent:
                    store.limit('portfolio_booking','global',20,86400)
                item=booking.appointment(payload.get('name',''),payload.get('phone',''),payload.get('start',''),payload.get('call_id',''))
                if portfolio_agent:
                    item.update(status='pending_confirmation',reminders=[])
                with store.locked_session(token) as current:
                    if current.get('agent_id')!=state.get('agent_id'):
                        raise ValueError('The agent session changed. Refresh and try again.')
                    saved=register_request(current,item,notify_owner=portfolio_agent)
                if portfolio_agent:
                    email_status=notify_owner(store,store.key(token),saved['id'])
                    if email_status!='sent':
                        return self.respond(503,{'error':'The request is saved, but its email notification is still processing.'})
                    return self.respond(200,{'status':'consultation request emailed','appointment_id':saved['id'],'email_status':email_status,'notice':'This is a request, not a confirmed appointment. Trisheeta will contact the visitor to confirm availability.'})
                return self.respond(200,{'status':'simulated booking created','appointment_id':saved['id'],'notice':'Demo only. No real appointment or message was created.'})
            if action=='retry_email':
                portfolio_agent=is_portfolio_source((state.get('profile') or {}).get('source_url',''))
                if not portfolio_agent or not state.get('agent_id'):
                    raise ValueError('Email retry is available only for the portfolio agent.')
                store.limit('portfolio_booking_retry',token,5,86400)
                status=notify_owner(store,store.key(token),payload.get('id'))
                return self.respond(200,{'email_status':status})
            if action=='reply':
                with store.locked_session(token) as state: result=booking.reply(state,payload.get('id'),payload.get('reply'))
                return self.respond(200,{'status':result})
            if action=='revenue':
                return self.respond(200,booking.revenue(state,payload.get('value',0)))
            raise ValueError('Unknown action.')
        except BookingEmailNotConfigured as exc: return self.respond(503,{'error':str(exc)})
        except BookingEmailDeliveryError as exc: return self.respond(502,{'error':str(exc)})
        except StorageUnavailable as exc: return self.respond(503,{'error':str(exc)})
        except (ValueError,TypeError,KeyError) as exc: return self.respond(400,{'error':str(exc)[:250]})
        except Exception as exc: return self.respond(502,{'error':'The operation could not be completed. Check the keys, limits, and try again.','stage':stage,'error_type':type(exc).__name__})
