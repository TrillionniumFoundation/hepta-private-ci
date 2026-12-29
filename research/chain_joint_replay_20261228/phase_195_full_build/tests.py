from pathlib import Path
import sys,unittest
sys.path.insert(0,str(Path(__file__).resolve().parent))
from verify import *
class Native(unittest.TestCase):
 def setUp(self):
  self.v=build();self.r,self.logs=readback()
 def assert_fails(self,msg):
  with self.assertRaisesRegex(ValueError,msg):check(self.v,self.r,self.logs)
 def test_run(self):self.assertEqual(check(self.v,self.r,self.logs),obj('result.json'))
 def test_program(self):
  self.r['records'][0]['exe']='changed'
  self.assert_fails('object pin')
 def test_wrong_release(self):
  self.r['commit']='missing'
  self.assert_fails('test pin')
 def test_missing(self):
  del self.logs['ext4-0']
  self.assert_fails('calls')
 def test_torn(self):
  self.logs['ext4-1']=self.logs['ext4-1'][:-1]
  self.assert_fails('receipt bytes')
 def test_ignored(self):
  self.r['roster']['ext4-1']=False
  self.assert_fails('ignore')
 def test_renamed(self):
  self.r['tests'][0][-1]+='_other'
  self.assert_fails('present')
 def test_status(self):
  self.r['status']['ext4-0']=0
  self.assert_fails('record')
 def test_boundary(self):
  for i,(ns,b,step) in enumerate([(201818378,9,'reply_body'),(208297762,0,'reply_header'),(204298092,0,'reply_header')]):
   self.assertIn(f'ordinal=1 kind=2 last_stage={step} elapsed_ns={ns} received_bytes={b}',self.logs[f'ext4-{i}'])
if __name__=='__main__':unittest.main()
