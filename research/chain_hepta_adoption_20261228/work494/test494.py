"""Small source-independent checks for the reader, arithmetic, and frozen aggregates."""
from fractions import Fraction
from io import BytesIO
from pathlib import Path
import math
import runpy
import struct
import unittest
from zipfile import ZipFile,ZIP_DEFLATED
P=Path(__file__).resolve().parent
a=runpy.run_path(str(P/'project494.py'))
v=runpy.run_path(str(P/'verify494.py'))

class Cases(unittest.TestCase):
    def test_numeric_zip(self):
        f=BytesIO()
        header=repr(dict(descr='<f8',fortran_order=False,shape=(2,2))).encode().ljust(117)+b'\n'
        values=(-.25,1.,.75,1e-15)
        content=b'\x93NUMPY\x01\x00'+len(header).to_bytes(2,'little')+header+struct.pack('<4d',*values)
        with ZipFile(f,'w',compression=ZIP_DEFLATED) as z:z.writestr('a.npy',content)
        self.assertEqual(a['arrays'](f,{'a':(2,2)},True)['a'],values)
    def test_direction(self):
        x=[(j-10)/8 for j in range(20)]
        y=[(-1)**j/16 for j in range(20)]
        p,r=a['products20'](x,y)
        self.assertEqual(Fraction(p),r)
        self.assertEqual(p,-10/128)
    def test_perfect_target_if_allowed_to_wait(self):
        # Synthetic exact value only for the late equation. U=0 is a placeholder at the root.
        early=(0.,)*4
        final=tuple(float(i==j) for i in range(4) for j in range(4))
        ctx=(1.,.5,0.)
        q=early+final
        self.assertTrue(a['budget'](q))
        obs,err,_,_=a['residual'](early,final,0.,(-math.sqrt(.5),0,0,0,0,0,0),q,ctx)
        self.assertEqual(max(obs),0.)
        self.assertLess(err['late'],1e-15)
        self.assertLess(err['stop'],1e-15)
        self.assertAlmostEqual(err['root'],.5+.15*(math.sqrt(1.5)-1),places=14)
    def test_scope(self):
        outcome=v['verify']()
        self.assertEqual(outcome['compared_flow_outputs'],5920)
        self.assertEqual(outcome['heldout']['contexts_by_failed_seeds_0_to_4'],[3,3,4,2,24])
        self.assertEqual(outcome['heldout']['strict_gain'],113)
        self.assertEqual(outcome['heldout']['all_above_target'],31)
        self.assertEqual(outcome['known']['strict_gain'],4)
        self.assertEqual(outcome['actual_training_steps'],0)
if __name__=='__main__':unittest.main()
