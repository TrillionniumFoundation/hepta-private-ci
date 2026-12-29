import unittest,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from numeric import read,validate_curve,compare
class Curve(unittest.TestCase):
 def setUp(self):
  self.q,self.t,self.h=read()
 def test_exact(self):self.assertEqual(compare()['points'],401)
 def test_row(self):
  with self.assertRaisesRegex(ValueError,'grid size'):validate_curve(self.t[1:],self.h)
 def test_sum(self):
  self.t[2]['q_text']=str(float(self.t[2]['q_text'])*4)
  with self.assertRaisesRegex(ValueError,'q_text'):validate_curve(self.t,self.h)
 def test_endpoint(self):
  self.t[0]['solution_kind']='finite_softmax_interior'
  with self.assertRaisesRegex(ValueError,'endpoint'):validate_curve(self.t,self.h)
 def test_theory(self):
  with self.assertRaisesRegex(ValueError,'theory'):validate_curve(self.t,self.h[::-1])
if __name__=='__main__':unittest.main()
