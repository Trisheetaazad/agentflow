"""Server-only Supabase storage with expiring sessions and atomic quota counters."""
from contextlib import contextmanager
from datetime import datetime, timezone
import hashlib
import os
import secrets
import time
import requests

class StorageUnavailable(RuntimeError):
    pass

class Store:
    def __init__(self, url=None, token=None):
        self.url=(url or os.getenv('SUPABASE_URL','')).rstrip('/')
        self.token=token or os.getenv('SUPABASE_SECRET_KEY','')
        if not self.url.startswith('https://') or not self.token:
            raise StorageUnavailable('Demo storage is not configured.')
        self.headers={'apikey':self.token,'Content-Type':'application/json'}
        # Legacy service_role credentials are JWTs; newer sb_secret_ keys are not.
        if not self.token.startswith('sb_secret_'):
            self.headers['Authorization']='Bearer '+self.token
    def request(self,method,path,**kwargs):
        try:
            r=requests.request(method,self.url+'/rest/v1/'+path,headers={**self.headers,**kwargs.pop('headers',{})},timeout=8,**kwargs)
            r.raise_for_status()
            return r.json() if r.content else None
        except (requests.RequestException,ValueError) as exc:
            raise StorageUnavailable('Demo storage is temporarily unavailable.') from exc
    @staticmethod
    def key(token):
        if not isinstance(token,str) or len(token)<40 or len(token)>128:
            raise ValueError('Invalid demo session.')
        return hashlib.sha256(token.encode()).hexdigest()
    @staticmethod
    def active(): return 'gt.'+datetime.now(timezone.utc).isoformat()
    def create(self):
        # Cleanup expired sessions and counters when someone starts a new demo.
        self.request('POST','rpc/agentflow_cleanup',json={})
        token=secrets.token_urlsafe(32)
        self.request('POST','agentflow_sessions',json={'session_hash':self.key(token),'state':{'created':int(time.time()),'appointments':[],'opt_outs':[]}})
        return token
    def row(self,key):
        rows=self.request('GET','agentflow_sessions',params={'session_hash':'eq.'+key,'expires_at':self.active(),'select':'state,revision'})
        if not rows: raise ValueError('This demo session expired. Start a new session.')
        return rows[0]
    def load(self,token): return self.row(self.key(token))['state']
    @contextmanager
    def locked_session(self,token):
        with self.locked_key(self.key(token)) as state: yield state
    @contextmanager
    def locked_key(self,key):
        if not isinstance(key,str) or len(key)!=64 or any(c not in '0123456789abcdef' for c in key):
            raise ValueError('Invalid demo session.')
        row=self.row(key); state=row['state']; revision=row['revision']
        yield state
        # Compare-and-swap prevents two simultaneous requests from silently losing a booking.
        response=self.request('PATCH','agentflow_sessions',params={'session_hash':'eq.'+key,'revision':'eq.'+str(revision),'expires_at':self.active()},headers={'Prefer':'return=representation'},json={'state':state,'revision':revision+1})
        if not response: raise ValueError('Session changed or expired. Please try again.')
    def register_hook(self,hook,token):
        key=self.key(token)
        response=self.request('PATCH','agentflow_sessions',params={'session_hash':'eq.'+key,'expires_at':self.active()},headers={'Prefer':'return=representation'},json={'hook_hash':hashlib.sha256(hook.encode()).hexdigest()})
        if not response: raise ValueError('This demo session expired. Start a new session.')
    def lookup_hook(self,hook):
        rows=self.request('GET','agentflow_sessions',params={'hook_hash':'eq.'+hashlib.sha256(hook.encode()).hexdigest(),'expires_at':self.active(),'select':'session_hash'})
        return rows[0]['session_hash'] if rows else None
    def limit(self,scope,subject,maximum,seconds):
        digest=hashlib.sha256(str(subject).encode()).hexdigest()
        count=self.request('POST','rpc/agentflow_take_limit',json={'p_key':scope+':'+digest,'p_seconds':seconds})
        if int(count)>maximum: raise ValueError('Demo limit reached. Try again later or use your own API keys.')
