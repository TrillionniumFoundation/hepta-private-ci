import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from verify import *
class Test(unittest.TestCase):
 def test_receipt(self):
  self.assertEqual(check(*inputs()),dict(passed=23,failed=list(range(23,28)),executables=15,all_rosters=130,ignored=2,production=False))
 def test_mismatch(self):
  for k,v in [('index',2),('name',''),('case',''),('bytes',-1),('exe_hash',''),('sha256',''),('code',0),('passed',True),('elapsed_ns',-1)]:
   with self.subTest(k=k):
    x=inputs();x[3][23][k]=v
    self.assertRaises(ValueError,check,*x)
 def test_order(self):
  x=inputs();x[3].reverse()
  self.assertRaises(ValueError,check,*x)
 def test_incomplete(self):
  x=inputs();x[4].pop('24')
  self.assertRaises(ValueError,check,*x)
 def test_wrong_output(self):
  x=inputs();x[4]['24']=x[4]['23']
  self.assertRaises(ValueError,check,*x)
 def test_ignored(self):
  x=inputs();x[1][x[2][20][0]]['ignored']=''
  self.assertRaises(ValueError,check,*x)
 def test_duplicated(self):
  x=inputs();x[2][2]=x[2][3]
  self.assertRaises(ValueError,check,*x)
 def test_outer(self):
  x=list(inputs());x[0]=x[0].replace('status 23 101','status 23 0')
  self.assertRaises(ValueError,check,*x)
if __name__=='__main__':unittest.main()
