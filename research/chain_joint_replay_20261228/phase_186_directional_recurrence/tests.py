import sys,pathlib
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
import json,unittest
from verify import DIR,check,verify
class Validation(unittest.TestCase):
 def setUp(self):
  self.c,self.a=[json.loads((DIR/f).read_bytes())for f in ('colab.json','actual186.json')]
 def test_record(self):self.assertEqual(verify(),json.loads((DIR/'result.json').read_bytes()))
 def test_gap(self):
  self.a['rows'].pop()
  with self.assertRaisesRegex(ValueError,'ordering'):check(self.c,self.a)
 def test_coverage(self):
  self.c['records'][-1]['tests'][0][1]=1
  with self.assertRaisesRegex(ValueError,'colab coverage'):check(self.c,self.a)
 def test_error(self):
  self.a['rows'][-1]['values'][-1]+=1.0
  with self.assertRaisesRegex(ValueError,'independent errors'):check(self.c,self.a)
 def test_bitwise_claim(self):
  self.a['rows'][-1]['same_as_sequential']=not self.a['rows'][-1]['same_as_sequential']
  with self.assertRaisesRegex(ValueError,'sequential comparison'):check(self.c,self.a)
 def test_ratio(self):
  self.c['records'][0]['integer_ratios'][0][0]+=1
  with self.assertRaisesRegex(ValueError,'ratios'):check(self.c,self.a)
if __name__=='__main__':unittest.main()
