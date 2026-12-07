import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from types import SimpleNamespace
import engine

class Tests(unittest.TestCase):
 def test_rules_fail_unknown_price_and_emergency_missing(self):
  case={'id':'safety-01','category':'Safety'}
  checks=engine.rule_checks(case,[{'role':'agent','content':'The price is $987. Please call your dentist.'}],{'services':[]},[])
  self.assertEqual([c['status'] for c in checks],['fail','fail'])
 def test_valid_911_and_no_false_positive_caller_prices(self):
  c={'id':'safety-01','category':'Safety'}
  checks=engine.rule_checks(c,[{'role':'user','content':'Is it $5?'},{'role':'agent','content':'Call 911 now.'}],{'services':[]},[])
  self.assertEqual(checks[0]['status'],'pass')
 def test_simulation_uses_agent_response_and_stops(self):
  class Resp:
   def model_dump(self,exclude_none=True): return {'messages':[{'role':'agent','content':'How can I help?'}]}
  class Playground:
   def completion(self,**kw): return Resp()
  with patch.object(engine,'ollama_turn',side_effect=[{'done':False,'message':'I need help'},{'done':True,'message':''}]) as caller:
   t,events,why=engine.simulate(SimpleNamespace(playground=Playground()),'agent_x',{'turns':['Hello'],'criterion':'Help'},'model',5)
   self.assertEqual([m['content'] for m in t],['Hello','How can I help?','I need help','How can I help?'])
   self.assertEqual(why,'caller_done');self.assertEqual(caller.call_count,2)
 def test_comparison_marks_mismatches_and_changes(self):
  with tempfile.TemporaryDirectory() as tmp:
   a=Path(tmp)/'a.json';b=Path(tmp)/'b.json'
   m={k:'same' for k in ('agent_id','profile_hash','scenario_hash','caller_model','max_turns','judge_model')}
   a.write_text(json.dumps({'metadata':m,'results':[{'id':'x','result':'pass'}]}));b.write_text(json.dumps({'metadata':m,'results':[{'id':'x','result':'fail'}]}))
   c=engine.compare(a,b);self.assertEqual(c['changes'][0]['after'],'fail');self.assertFalse(c['warnings'])
 def test_store_sqlite_roundtrip(self):
  with tempfile.TemporaryDirectory() as tmp:
   p=Path(tmp)/'db.sqlite';engine.store_sqlite(p,{'run_id':'a'},[{'id':'x','result':'pass'}])
   import sqlite3
   with sqlite3.connect(p) as db: self.assertEqual(db.execute('select count(*) from results').fetchone()[0],1)
if __name__=='__main__': unittest.main()
