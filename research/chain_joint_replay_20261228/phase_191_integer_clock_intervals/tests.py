from pathlib import Path
import json,sys,unittest,hashlib
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from minimum import solve,main,interval
from verify import report,hosts
def read(n):return json.loads((D/n).read_bytes())
class Clock(unittest.TestCase):
 def test_positive(self):
  v=solve([(0,0,0,0),(1,1,2,2),(2,2,4,4)])
  self.assertEqual((v['rate'],v['min_ns']),('2',0))
 def test_repeated(self):
  v=solve([(0,0,7,7),(10,10,7,7)])
  self.assertEqual(v['min_ns'],1)
 def test_padding(self):
  self.assertEqual(solve([(0,0,0,0),(1,1,4,4),(2,2,4,4)])['min_ns'],1)
 def test_one(self):
  with self.assertRaises(ValueError):solve([(0,0,0,0)])
 def test_disjoint(self):
  with self.assertRaises(ValueError):solve([(0,1,0,0),(1,1,1,1)])
 def test_width(self):
  with self.assertRaises(ValueError):solve([(0,-1,0,0),(1,1,1,1)])
 def test_gate(self):
  e=read('gate.json');r=read('receiver.json')
  self.assertEqual(r['after'],r['dest'])
  self.assertEqual(e['exit'],0)
  self.assertIn('inputs '+r['tree']+' 31f8d97b2f22efa969b597b175fb09e620b3d8dd0a041ce92868b5945b3fff90 23',e['output'])
  self.assertEqual(e['output'].count(' HOLD_NO_GO 18 13 None'),4)
  self.assertEqual(e['output'].count('--require-qualified 3 '),2)
 def test_fit(self):
  self.assertEqual(json.loads(json.dumps(report())),read('result.json'))
 def test_answer(self):
  a=main()
  self.assertEqual(a,read('minimum.json'))
  for host in hosts:
   for name,d in read('result.json')['results'][host]['fits'].items():
    self.assertLessEqual(a[host][name]['min_ns'],d['unit_extra_ns'])
    self.assertEqual(d['affine_feasible'],a[host][name]['min_ns']==0)
 def test_capture(self):
  for name,h in read('logs.json').items():
   q=read(name)
   out=json.dumps(q['data'],separators=(',',':'))+'\n\n'
   self.assertEqual(hashlib.sha256(out.encode()).hexdigest(),h['sha256'])
   self.assertEqual(q['job_id'],h['job'])
if __name__=='__main__':unittest.main()
