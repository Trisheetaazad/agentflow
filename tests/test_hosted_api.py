import contextlib
import hashlib
import importlib.util
import json
import threading
import unittest
from datetime import datetime, timedelta, timezone
from http.server import ThreadingHTTPServer
from unittest.mock import patch
from urllib.request import Request, urlopen
from urllib.error import HTTPError


def load(name, path):
    spec=importlib.util.spec_from_file_location(name,path); module=importlib.util.module_from_spec(spec); spec.loader.exec_module(module); return module
api=load('workflow_api','api/workflow.py')
callback=load('booking_api','api/booking.py')
class FakeStore:
    states={}; data={}; n=0
    def create(self):
        type(self).n+=1; token=str(type(self).n).zfill(43); self.states[self.key(token)]={'appointments':[],'opt_outs':[]}; return token
    def key(self,token): return hashlib.sha256(token.encode()).hexdigest()
    def load(self,token):
        if self.key(token) not in self.states: raise ValueError('Session expired')
        return self.states[self.key(token)]
    @contextlib.contextmanager
    def locked_session(self,token): yield self.load(token)
    @contextlib.contextmanager
    def locked_key(self,key): yield self.states[key]
    def limit(self,*args): pass
    def register_hook(self,hook,token): self.data[hashlib.sha256(hook.encode()).hexdigest()]=self.key(token)
    def lookup_hook(self,hook): return self.data.get(hashlib.sha256(hook.encode()).hexdigest())

class FlowTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.api_server=ThreadingHTTPServer(('127.0.0.1',0),api.handler)
        cls.hook_server=ThreadingHTTPServer(('127.0.0.1',0),callback.handler)
        for server in (cls.api_server,cls.hook_server): threading.Thread(target=server.serve_forever,daemon=True).start()
    @classmethod
    def tearDownClass(cls):
        cls.api_server.shutdown();cls.hook_server.shutdown()
        cls.api_server.server_close();cls.hook_server.server_close()
    def post(self,server,data,headers=None):
        r=Request('http://127.0.0.1:%s/'%server.server_port,data=json.dumps(data).encode(),headers={'Content-Type':'application/json',**(headers or {})},method='POST')
        try:
            with urlopen(r) as response:return response.status,json.load(response)
        except HTTPError as response:return response.code,json.load(response)
    def test_isolated_agent_to_booking_reply_and_revenue(self):
        FakeStore.states={};FakeStore.data={};FakeStore.n=0
        profile={'name':'Example','summary':'','services':['Cleaning'],'hours':'','phone':'','source_url':'https://example.com/'}
        captured={}
        def create(p,key,url,token):
            captured.update(token=token,url=url);return {'agent_id':'agent_1','llm_id':'llm_1'}
        with patch.object(api,'Store',FakeStore),patch.object(callback,'Store',FakeStore),patch.dict('os.environ',{'PUBLIC_BASE_URL':'https://example.com'}),patch('workflow.safe_fetch.read_page',return_value={'url':'https://example.com/','text':'test'}),patch('workflow.providers.extract_profile',return_value=profile),patch('workflow.providers.create_agent',side_effect=create),patch('workflow.providers.run_qa',return_value=[{'id':'services','result':'review'}]):
            _, s=self.post(self.api_server,{'action':'session'}); token=s['session']
            _, s=self.post(self.api_server,{'action':'session'}); other=s['session']
            base={'session':token,'key_mode':'own','gemini_key':'test','retell_key':'test'}
            self.assertEqual(self.post(self.api_server,{**base,'action':'extract','url':'https://example.com'})[0],200)
            self.assertEqual(self.post(self.api_server,{**base,'action':'review','profile':profile,'confirmed':True})[0],200)
            self.assertEqual(self.post(self.api_server,{**base,'action':'create'})[0],200)
            self.assertEqual(self.post(self.api_server,{**base,'action':'qa','case_id':'services'})[1]['results'][0]['id'],'services')
            start=(datetime.now(timezone.utc)+timedelta(days=2)).isoformat()
            payload={'call':{'agent_id':'agent_1','call_id':'call_1'},'args':{'name':'Demo','phone':'5550100','start':start}}
            self.assertEqual(self.post(self.hook_server,payload,{'Authorization':'Bearer invalid'})[0],401)
            status,result=self.post(self.hook_server,payload,{'Authorization':'Bearer '+captured['token']})
            self.assertEqual(status,200)
            self.assertEqual(self.post(self.hook_server,payload,{'Authorization':'Bearer '+captured['token']})[1]['appointment_id'],result['appointment_id'])
            self.assertEqual(len(self.post(self.api_server,{'action':'state','session':other})[1]['appointments']),0)
            self.assertEqual(self.post(self.api_server,{'action':'revenue','session':token,'value':150})[1]['simulated_active_value'],150)
            self.assertEqual(self.post(self.api_server,{'action':'reply','session':token,'id':result['appointment_id'],'reply':'X'})[1]['status'],'cancelled')
            self.assertEqual(self.post(self.api_server,{'action':'revenue','session':token,'value':150})[1]['simulated_active_value'],0)

    def test_portfolio_callback_requires_consent_and_emails_only_once(self):
        FakeStore.states={};FakeStore.data={};FakeStore.n=0
        token=FakeStore().create(); key=FakeStore().key(token); hook='h'*43
        FakeStore.states[key].update({
            'profile':{'source_url':'https://trisheetaazad.github.io/portfolio/'},
            'agent_id':'portfolio_agent',
            'hook_token':hook,
        })
        FakeStore().register_hook(hook,token)
        payload={
            'call':{'agent_id':'portfolio_agent','call_id':'portfolio-call'},
            'args':{
                'name':'Visitor Example',
                'phone':'5550100',
                'start':(datetime.now(timezone.utc)+timedelta(days=2)).isoformat(),
            },
        }
        with patch.object(callback,'Store',FakeStore),patch('workflow.booking_requests.send_portfolio_booking_email') as send:
            status,_=self.post(self.hook_server,payload,{'Authorization':'Bearer '+hook})
            self.assertEqual(status,400)
            self.assertEqual(FakeStore.states[key]['appointments'],[])
            payload['args']['consent']=True
            status,result=self.post(self.hook_server,payload,{'Authorization':'Bearer '+hook})
            self.assertEqual(status,200)
            self.assertEqual(result['status'],'consultation request emailed')
            self.assertIn('not a confirmed appointment',result['notice'])
            appointment=FakeStore.states[key]['appointments'][0]
            self.assertEqual(appointment['status'],'pending_confirmation')
            self.assertEqual(appointment['email_status'],'sent')
            duplicate_status,duplicate=self.post(self.hook_server,payload,{'Authorization':'Bearer '+hook})
            self.assertEqual(duplicate_status,200)
            self.assertEqual(duplicate['appointment_id'],result['appointment_id'])
            send.assert_called_once()

if __name__=='__main__':unittest.main()
