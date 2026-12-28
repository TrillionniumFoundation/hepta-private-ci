"""Cross-check rational bounds against exhaustive paired observations and Decimal."""
from decimal import Decimal, localcontext
from fractions import Fraction as F
from itertools import product, combinations_with_replacement
import json
from math import prod
from pathlib import Path
import unittest

from root_coupling import (BETS, HOME, LAWS, LIMIT, N, SCALE, TARGET, coupling,
                           logs, moments, polynomial, produce, sources, sqrt_up, witness)


def dec(x):
    return Decimal(x.numerator)/Decimal(x.denominator)


def evidence(row,t,b):
    return prod(1+b*(x-t)/(2+t) for x in row)


class CoupledTests(unittest.TestCase):
    def test_integer_intervals(self):
        with localcontext() as ctx:
            ctx.prec=90
            for j in range(-160,120,3):
                for mult in (F(1),F(19,15),F(32767,16384)):
                    x = F(2)**j*mult
                    a,b = logs(x)
                    self.assertLessEqual(dec(a),dec(x).ln())
                    self.assertGreaterEqual(dec(b),dec(x).ln())
                    self.assertLess(b-a,F(1,10**27))
                    self.assertGreaterEqual(sqrt_up(x)**2,x)
                    self.assertLess(sqrt_up(x)-F(1,10**34),F(dec(x).sqrt()))

    def test_bound_lower_polynomial(self):
        with localcontext() as ctx:
            ctx.prec=82
            for r,t,f in product((F(-3,2),F(0),F(1,9),F(2)),(-1,TARGET,1),BETS):
                g,a,k = polynomial(r,t,f)
                for x in (F(i,7) for i in range(-14,15)):
                    self.assertLessEqual(dec(g+a*(x-r)-k*(x-r)**2),
                                         dec(evidence([x],t,f)).ln())

    def test_moments_include_capped(self):
        for row in combinations_with_replacement(map(F,(-2,-1,0,1,2)),5):
            m = sum(x!=0 for x in row)
            if abs(sum(row))==2*m:
                continue
            for b in BETS:
                c = evidence(row,TARGET,b)
                for z in (c,min(c,F(1,2))):
                    self.assertGreaterEqual(moments(5,m,sum(row),TARGET,b,z),
                                            sum(v*v for v in row))

    def test_all_two_slot_pairs(self):
        total=0
        values=tuple(map(F,(-2,-1,0,1,2)))
        with localcontext() as ctx:
            ctx.prec=82
            for a,b in product(list(product(values,repeat=2)),repeat=2):
                s = [sum(a),sum(b)]
                q = [sum(x*x for x in row) for row in (a,b)]
                y = [min(x,z) for x,z in zip(a,b)]
                l,u = coupling(2,s,q)
                self.assertLessEqual(l,sum(y))
                self.assertLessEqual(sum(y),u)
                for f in (F(1,2),F(15,16)):
                    # Two common zero slots outside the paired support.
                    w = witness(4,2,s,q,TARGET,f,True)
                    self.assertLessEqual(dec(w),dec(evidence(y+[F(),F()],TARGET,f)).ln())
                    total+=1
        self.assertEqual(total,1250)

    def test_unequal_support_counterexample(self):
        # Equal numbers of nonzeros do not imply a common support.
        s,q=[F(1)]*2,[F(1)]*2
        self.assertEqual(coupling(1,s,q)[0],1)
        self.assertEqual(coupling(2,s,q)[0],0)
        self.assertEqual(sum(map(min,[1,0],[0,1])),0)
        with self.assertRaises(ValueError):
            coupling(1,[2,2],[1,1])

    def test_decimal_published_bounds(self):
        saved = json.loads(Path(__file__).with_name("root_coupling.json").read_bytes())
        self.assertEqual(saved,produce())
        raw = json.loads((HOME/"STATISTICS.public.json").read_bytes())
        base = {(x["law"],x["coordinate"]):Decimal(x["component_lower"][0])
                for x in raw["coordinates"]}
        with localcontext() as ctx:
            ctx.prec=84
            for name,m,s,q in sources():
                report=saved["rows"][name]
                t=dec(TARGET)
                k=1/(16*(2+t))
                sq=[]
                for j,law in enumerate(LAWS):
                    x=dec(s[j])
                    z=1+k*(x/m-t)
                    residual=m*z.ln()+(N-m)*(1-k*t).ln()-base[law,name].ln()
                    delta=k*(2-x/m)/z
                    second=x*x/m+residual*(2-x/m)**2/(delta-(1+delta).ln())
                    self.assertGreaterEqual(dec(q[j]),second)
                    self.assertLess(dec(q[j])-second,Decimal('1e-22'))
                    sq.append(second)
                x,y=map(dec,s)
                sigma=(m*sq[0]-x*x).sqrt()+(m*sq[1]-y*y).sqrt()
                l=(x+y-((x-y)**2+sigma**2).sqrt())/2
                self.assertEqual(report["paired_empirical_lower_units"],int(
                    (l*SCALE/N).to_integral_value(rounding="ROUND_FLOOR")))
                for idx,law in enumerate((*LAWS,"paired")):
                    paired=law=="paired"
                    r=report["paired_diagnostic"] if paired else report["fixed_laws"][law]
                    b=dec(F(r["bet"]))
                    t=Decimal(r["units"])/SCALE
                    d=b/(2+t)
                    left=l if paired else dec(s[idx])
                    right=min(x,y) if paired else left
                    v=sum(sq)-(x+y-l)**2/m if paired else sq[idx]
                    p=(v+2*left)/(left+2*m)
                    at=1+d*(p-t)
                    slope=d/at
                    coeff=((at/(1-b)).ln()-slope*(2+p))/(2+p)**2
                    z=max(left,min(right,x+y-m*(p+slope/(2*coeff))))
                    if paired:
                        v=sum(sq)-(x+y-z)**2/m
                    e=((N-m)*(1-d*t).ln()+m*at.ln()+slope*(z-m*p)
                       -coeff*(v-2*p*z+m*p*p))
                    self.assertGreater(e,Decimal(len(BETS)*LIMIT).ln())
                k=report["positive_sufficient_union_limit"]
                if k:
                    self.assertGreater(coupling(k,s,q)[0],0)
                    self.assertLessEqual(coupling(k+1,s,q)[0],0)
        self.assertFalse(saved["new_confirmatory_claim"] or saved["production_eligible"])

    def test_refuse_bad_inputs(self):
        for x in (0,-1,1.25,True):
            with self.assertRaises(ValueError):
                logs(x)
        for c in (0,-1,1000,F(0),0.5):
            with self.assertRaises(ValueError):
                moments(8,3,F(1),TARGET,F(1,16),c)


if __name__=="__main__":
    unittest.main()
