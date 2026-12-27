"""Independent exact F32 norm contracts; no model or retained training arrays."""
import math,unittest
from fractions import Fraction
import numpy as np
from solve40 import integers,exact_layer,summarize_norm

class ExactNormContract(unittest.TestCase):
 def test_dyadic_decoder_full_range_and_signed_zero(self):
  bits=np.array([0,0x80000000,1,0x80000001,0x00800000,0x3f800000,0xbf000000,0x7f7fffff],dtype=np.uint32)
  values=bits.view(np.float32)
  actual=list(integers(values))
  expected=[int(Fraction(float(x))*(1<<149)) for x in values]
  self.assertEqual(actual,expected)
 def test_exact_norm_against_independent_fraction(self):
  parent=np.array([[1.,-2.],[.125,0.]],dtype=np.float32)
  candidate=np.array([[1.00390625,-2.],[.125,2**-149]],dtype=np.float32)
  q=sum(Fraction(float(x))**2 for x in parent.reshape(-1))
  n=sum((Fraction(float(a))-Fraction(float(b)))**2 for a,b in zip(candidate.reshape(-1),parent.reshape(-1)))
  result=exact_layer(candidate,parent)
  self.assertEqual(result["q"],int(q*(1<<298)));self.assertEqual(result["n"],int(n*(1<<298)))
  self.assertEqual(result["within"],n<=q/Fraction(40000))
 def test_layer_and_global_are_both_required(self):
  parent=np.array([1.],dtype=np.float32)
  good=exact_layer(np.array([1+1/256],dtype=np.float32),parent)
  bad=exact_layer(np.array([1+1/128],dtype=np.float32),parent)
  self.assertTrue(good["within"]);self.assertFalse(bad["within"])
  # A .00390625 layer change is within .005 but fails a one-layer .0025 global ball.
  self.assertFalse(summarize_norm({"one":good})["exact_global_pass"])
  self.assertFalse(summarize_norm({"one":bad})["all_layers_and_global_pass"])
 def test_nonfinite_f32_rejected(self):
  for value in (float("inf"),float("-inf"),float("nan")):
   with self.assertRaises(RuntimeError):list(integers(np.array([value],dtype=np.float32)))
if __name__=="__main__":unittest.main()
