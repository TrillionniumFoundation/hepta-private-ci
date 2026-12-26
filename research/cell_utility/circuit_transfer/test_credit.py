from fractions import Fraction as Q
from hashlib import sha256
import json
import unittest

from credit import HERE,METHODS,PIN,PLAN,combine,estimate,predict


class TestCredit(unittest.TestCase):
    def test_predictable(self):
        for n in range(22):
            for h in range(n+1):
                for k in METHODS:
                    m=predict(k,5*h-n,n)
                    self.assertGreaterEqual(m,-1)
                    self.assertLessEqual(m,4)
                    for y in (False,True):
                        r=5*int(y)-1
                        self.assertEqual(estimate(k,1,m,y),r)
                        hit=estimate(k,-1,m,y)
                        blind=estimate(k,-1,m,None)
                        if k=="prediction":
                            self.assertEqual(hit,blind)
                        else:
                            self.assertEqual(hit+7*blind,-8*r)
                            self.assertEqual((hit+r)**2+7*(blind+r)**2,56*(r-m)**2)
        with self.assertRaises(ValueError):
            predict("plain",2,1)
        with self.assertRaises(ValueError):
            estimate("plain",1,Q(0),None)

    def test_archive(self):
        data=json.loads((HERE/"credit_result.json").read_bytes())
        self.assertEqual(data["previous"],PIN)
        self.assertEqual(data["plan"],PLAN)
        self.assertEqual(data["implementation"],sha256((HERE/"credit.py").read_bytes()).hexdigest())
        fixed=[]
        won=0
        for name,pin in data["files"].items():
            raw=(HERE/name).read_bytes()
            self.assertEqual(sha256(raw).hexdigest(),pin)
            d=json.loads(raw)
            fixed.extend(decode(o) for o in d["fixed"])
            gains=d["results"]["residual"]["total"]
            won+=int(min(Q(gains["vs_choose"]),Q(gains["vs_rotate"]))>0)
            for k,result in d["results"].items():
                total=result["total"]
                self.assertEqual(total["bytes"],26624)
                self.assertEqual(Q(total["net"]),Q(5*total["ok"]-total["calls"],5)-Q(13,32))
                self.assertEqual(Q(total["vs_choose"]),sum(Q(p["vs_old"]) for p in result["parts"]))
                if k=="plain":
                    self.assertEqual(total["changed"],0)
        self.assertEqual(combine(fixed),decode(data["fixed"]))
        self.assertEqual(won,data["wins"])
        self.assertTrue(data["better_loss"])
        self.assertFalse(data["passed"])


def decode(o):
    return {k:{f:Q(x) for f,x in row.items()} for k,row in o.items()}
