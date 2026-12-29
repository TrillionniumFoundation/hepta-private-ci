import unittest,json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from verify import load,verify,here
class Link(unittest.TestCase):
 def setUp(self):self.d=load()
 def change(self,n,k,v):
  x=json.loads(self.d[n]);x[k]=v;self.d[n]=json.dumps(x)
  with self.assertRaises(ValueError):verify(self.d)
 def test_all(self):self.assertEqual(verify(self.d),json.loads((here/'result.json').read_bytes()))
 def test_splice(self):self.change('normal185-published.json','dest','0'*40)
 def test_control(self):self.change('normalbuild185/linked185.json','caller','')
 def test_session(self):self.change('normalbuild185/linked185.json','report',json.loads(self.d['bridge194/first/linked194.json'])['report'])
 def test_cold(self):self.change('bridge194/first/linked194.json','cold','[]')
 def test_code(self):self.change('logs/rog-s194cli-failed.json','exit',0)
 def test_pair(self):self.change('bridge194/second/cli_only_194-verified.json','production',True)
 def test_counts(self):self.change('compat166/registry.json','added',[1,''])
if __name__=='__main__':unittest.main()
