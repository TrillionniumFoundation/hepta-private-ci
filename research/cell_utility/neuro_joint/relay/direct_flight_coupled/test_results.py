import json
from fractions import Fraction as F
from itertools import product
from unittest import TestCase
from .run import HERE,DATA,lock,digest
from .loss import value,reduce_rows,LAWS,POLICIES


def formula(tapes,p,mode,law,follow):
    """Conditional expectation by first acceptance, without bit tapes."""
    both = mode!="single" and (law=="copy" or (law=="write" and mode!="joint"))
    prob = p*(2-p) if both else p
    cost = {"single":11,"joint":13,"split":21,"retry":30-10*p}[mode]
    gain = -2*len(tapes)
    for tape in tapes:
        if not tape:
            continue
        x = tape[0][1]
        gain += x*prob-cost
        if len(tape)==1 or not follow:
            continue
        y = tape[1][1]
        assert 21<=x<=30
        if law=="session":
            gain += p*(y-(20 if mode=="retry" else cost))
        else:
            eligible = p if mode=="retry" and x<30 else prob
            gain += eligible*(y*prob-cost)
    return gain


class Readback(TestCase):
    def test_coefficients(self):
        d = json.loads((HERE/"results.json").read_bytes())
        archive = json.loads((DATA/"results.json").read_bytes())
        self.assertEqual(d["source"],lock())
        self.assertEqual(d["archive"],digest(archive))
        for role,key in product(("original","exchanged"),("matched","local","gate")):
            old,*fresh = [reduce_rows(p["methods"][key]["rows"]) for p in archive[role]["observed"]["panels"]]
            for name,tapes in (("old",[old]),("shuffled",fresh)):
                cases = d[role][key][name]["laws"]
                for law,mode,follow in product(LAWS,POLICIES,(False,True)):
                    row = cases[law][mode+("_continue" if follow else "_stop")]
                    raw = row["coeff"][0]
                    for i in range(9):
                        p = F(i,8)
                        self.assertEqual(value(raw,p),formula(tapes,p,mode,law,follow))
                    for a,b,s in row["sign"]["intervals"]:
                        self.assertGreater(s*value(raw,(F(a)+F(b))/2),0)
                    for a,b in row["sign"]["roots"]:
                        self.assertTrue(F(0)<=F(a)<=F(b)<=F(1))
                        self.assertLessEqual(F(b)-F(a),F(1,2**40))
                        self.assertLessEqual(value(raw,F(a))*value(raw,F(b)),0)
                    if role=="exchanged" and mode in ("split","retry"):
                        self.assertEqual(row["compare"],dict(intervals=[["0","1",-1]],roots=[]))

    def test_risk(self):
        # Enumerate all persistent states of the seven active deployments.
        d = json.loads((HERE/"results.json").read_bytes())
        rows = d["exchanged"]["matched"]["shuffled"]["laws"]["session"]["single_continue"]
        a = json.loads((DATA/"results.json").read_bytes())
        fresh = [reduce_rows(p["methods"]["matched"]["rows"])
                 for p in a["exchanged"]["observed"]["panels"][1:]]
        active = [t for t in fresh if t]
        self.assertEqual(len(active),7)
        for j in range(5):
            p = F(j,4)
            loss = 0
            for flags in product((0,1),repeat=len(active)):
                cash = -32
                for ok,tape in zip(flags,active,strict=True):
                    cash += sum(g-11 for _,g in tape) if ok else -11
                if cash<0:
                    loss += p**sum(flags)*(1-p)**(len(flags)-sum(flags))
            self.assertEqual(rows["risk"]["loss"][j],[str(loss),str(1-p)])
