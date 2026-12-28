"""Independent algebra, shape, byte and receipt checks for the sequential HIA head."""
from dataclasses import replace
from fractions import Fraction
from pathlib import Path
import json
import math
import unittest

from rls_reference import Frame, pack
from rls_checks import RLS, run

HERE=Path(__file__).resolve().parent


def receipt(name):
    return json.loads((HERE/(name+".json")).read_bytes())


class TestRLS(unittest.TestCase):
    def test_closed_form_two_updates(self):
        # X rows (1, 1) and (1, 0), lambda=1, identity prior for P, zero base.
        # Final Gram [[3, 1],[1, 2]], RHS [[1, 1],[1, 0]].
        f=Frame(2,2,1,0,(1.,0.,0.,1.),(0.,)*4,(1.,1.))
        p,w,s=f.parse(f.result()[1])
        self.assertEqual(s,(0.,0.))
        g=replace(f,label=1,inverse=p,weights=w,x=(1.,0.))
        p,w,s=g.parse(g.result()[1])
        self.assertAlmostEqual(s[0],1/3)
        self.assertEqual(s[1],0.)
        for x,k in zip(p+w,(2,-1,-1,3,1,2,2,-1),strict=True):
            self.assertAlmostEqual(x,float(Fraction(k,5)))
        for row in (f,g):
            h=replace(row,op=2,inverse=p,weights=w)
            p,w,_=h.parse(h.result()[1])
        for x,z in zip(p+w,f.inverse+f.weights,strict=True):
            self.assertAlmostEqual(x,z)

    def test_limits_and_sign(self):
        f=Frame(1,1,0,0,(1.,),(-0.,),(1.,))
        self.assertEqual(f.result(),(0,pack((1.,-0.,0.))))
        for delta in (0.,2.**-21,2.**-20):
            # At threshold the inverse update exceeds the allowed range.
            self.assertEqual(replace(f,op=2,inverse=(1.-delta,)).result(),(3,None))
        self.assertEqual(replace(f,op=2,inverse=(.75,),weights=(1.,)).result(),
                         (0,pack((3.,1.,1.))))
        for x in (math.nan,math.inf,math.nextafter(-4.,-5.)):
            self.assertEqual(replace(f,x=(x,)).result(),(2,None))
        self.assertEqual(replace(f,x=()).result(),(1,None))
        with self.assertRaises(ValueError):
            f.parse(b"x")

    def test_corpus(self):
        r=receipt("rls_checks")
        self.assertEqual(r["extra"],372)
        self.assertEqual(r["counts"],{"0":224,"2":25,"3":9})
        host=run(None)
        self.assertEqual(r["digest"],host["digest"])
        self.assertEqual(r["image"],RLS.image)
        self.assertEqual(receipt("native_rls_build")["native"]["artifact_sha256"],RLS.image)

    def test_observed_calls(self):
        r=receipt("rls_live")
        self.assertEqual(r["output"],RLS.image)
        self.assertEqual([h["events"] for h in r["heads"]],[45,20])
        for h,pin in zip(r["heads"],(
            "b03741eae7e6481c2326cfec1b79dd2e9dd3f0782fbaaa0d64e9227dcbdcd1ba",
            "e16314d0d5f53ed2f5a00c2261a26c7d82d652d141388a3824c9461b2fa272f8"),strict=True):
            self.assertEqual(h["calls"],pin)
            self.assertLess(max(*h["batch_max"],h["restored_max"],h["vs_stream"]),1.e-8)
            self.assertTrue(all(t>0 for t in h["update_ns"]))
        h=r["heads"][-1]
        self.assertEqual((h["queries"],h["correct"]),(1990,969))
        self.assertEqual(h["actions"],"071421b4665233dece0f67e21ff3869b49fa0e1acc2ee75543cacc173fe7704b")


if __name__=="__main__":
    unittest.main()
