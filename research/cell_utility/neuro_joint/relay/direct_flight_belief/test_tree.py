from fractions import Fraction as F
from itertools import product
from unittest import TestCase
from .tree import fit,worlds,LAWS,UNIT,FIELDS,trace,Policy,assess


class Small(TestCase):
    def setUp(self):
        self.rows = [(1,3,2,15),(2,6,2,27)]

    def test_enumerate(self):
        # Current observables do not distinguish the two deployments.
        trials = [self.rows,[(1,3,2,9),(2,6,2,21)]]
        for law in LAWS:
            sample = list(worlds(trials,law))
            self.assertEqual(sum(m for _,_,m in sample),2*UNIT)
            for full in (False,True):
                best = -10**9
                # First decision, then one binary decision per possible
                # observation including skip, failure and each gross value.
                options = (None,0,9,15) if full else (None,0,1)
                for prior in product((0,1),repeat=1+len(options)):
                    value = 0
                    for rows,bits,m in sample:
                        a = prior[0]
                        obs = bits[0]*(rows[0][3] if full else 1) if a else None
                        b = prior[1+options.index(obs)]
                        value += m*sum(d*(z*r[3]-11-2*full)
                                       for d,z,r in zip((a,b),bits,rows,strict=True))
                    best = max(value,best)
                model,opt = fit(trials,law,"gross" if full else "best",True)
                self.assertEqual(best,opt)

    def test_probe(self):
        rows = [self.rows]
        result = assess(rows,rows,"persistent","persistent",True,True)
        self.assertEqual(result["best"][12],UNIT)
        self.assertEqual(result["best"][0],F(9,2)*UNIT)
        self.assertEqual(result["myopic"][0],F(5,2)*UNIT)
        self.assertEqual(result["best"][14],F(1,4)*UNIT)
        self.assertEqual(result["best"][15],F(1,2)*UNIT)

    def test_skip(self):
        class NoRequest:
            def __getitem__(self,index):
                raise AssertionError("hidden status requested")
            def __iter__(self):
                yield from (1,0)
        empty = Policy(True,"blind")
        out = trace(empty,empty,self.rows,NoRequest(),"load")
        self.assertEqual(len(out),len(FIELDS))
        self.assertEqual((out[0],out[9],out[14]),(0,2,F(1,2)))

    def test_empty(self):
        for law in LAWS:
            trial = assess([[]],[[]],law,law,True,True)
            self.assertEqual(trial["best"],[0]*len(FIELDS))
            self.assertEqual(trial["controls"],[0]*3)
