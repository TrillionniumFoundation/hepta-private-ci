from decimal import Decimal as D,localcontext
import json
from pathlib import Path
from unittest import TestCase

from balanced_control import solve,balanced,peak,implicit
from balanced_interval import I,locate,root,Law,certify,irregular,PREC,MODES,SIZES


class Search(TestCase):
    def test_shape(self):
        for n in range(150):
            a = balanced(n)
            self.assertEqual(sum(a),n)
            self.assertLessEqual(max(a)-min(a),1)
            self.assertEqual(tuple(v+1 for v in a),balanced(n+4))

    def test_tie(self):
        self.assertEqual(peak(0,10,lambda x:-abs(2*x-7)),3)
        self.assertEqual(peak(2,7,lambda x:4),2)
        with self.assertRaises(ValueError):
            locate(7,lambda x:I(5))

    def test_endpoints(self):
        for k in range(1,11):
            for m in MODES:
                choice,_,_,_ = solve(k,m)
                self.assertEqual(choice.early,(0,)*4)
        self.assertEqual(implicit(0.),0.)

    def test_runtime_bound(self):
        for n in [0,-1,True,33,1.5,10**18]:
            with self.assertRaises(ValueError):
                solve(n,"complete")
        with self.assertRaises(ValueError):
            solve(8,"other")

    def test_carry(self):
        for k in range(1,33):
            for mode in MODES:
                choice,u,n,opts = solve(k,mode)
                self.assertLessEqual(n,k+1)
                self.assertEqual(len(opts),min(4,k+1))
                self.assertGreaterEqual(u,0)
                for j,w in enumerate(choice.late):
                    self.assertLessEqual(sum(w),k)
                    self.assertTrue(all(x==y if i!=j else y>=x for i,(x,y)
                                        in enumerate(zip(choice.early,w,strict=True))))

    def test_division(self):
        with self.assertRaises(ValueError):
            I(1)/I(0,1)
        with self.assertRaises(ValueError):
            I(1.25)
        with self.assertRaises(ValueError):
            I("-1").sqrt()

    def test_exact(self):
        with localcontext() as ctx:
            ctx.prec = PREC
            z = root(I(0))
            self.assertTrue(z.l<0<z.u)
            q = (I(2)/3)*3
            self.assertTrue(q.l<2<q.u)
            self.assertGreater(D(irregular()["improvement_lower"]),D(".17"))

    def test_bounds(self):
        with localcontext() as ctx:
            ctx.prec = PREC
            for k in (1,7,12,32):
                law = Law(k)
                for m in MODES:
                    cert = certify(law,m)
                    v,u,_,_ = solve(k,m)
                    self.assertEqual((v.early,u),(cert["early"],cert["peak"]))
                    self.assertLess(abs(float(cert["interval"][0])-v.value),1e-13)

    def test_retained(self):
        rootdir = Path(__file__).resolve().parent
        c = json.loads((rootdir/"balanced_compare.json").read_bytes())
        i = json.loads((rootdir/"balanced_interval.json").read_bytes())
        self.assertEqual([(v["k"],v["mode"]) for v in i["rows"]],
                         [(k,m) for k in SIZES for m in MODES])
        self.assertEqual(c["counts"]["moves"],4190976)
        self.assertEqual(c["counts"]["late_response"],3487168)
        self.assertLess(c["max_error"],2e-11)
        self.assertEqual(len(c["profiles"]),64)
        for ref,a in zip(c["profiles"],i["rows"][:64],strict=True):
            self.assertEqual((a["k"],a["mode"],a["peak"],a["early"]),
                             (ref["k"],ref["mode"],ref["late_peak"],ref["early"]))
            self.assertLess(abs(float(a["interval"][0])-ref["value"]),1e-13)
            self.assertGreater(D(a["minimum_margin"]),D(0))

    def test_mismatch(self):
        self.assertNotEqual(solve(12,"complete")[0].value,solve(12,"deadline")[0].value)
