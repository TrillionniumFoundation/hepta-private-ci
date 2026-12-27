"""CPU recomputation for all frozen predictions. Never require exact floating-point timing."""
from copy import deepcopy
import json
import unittest

from ballot_audit import TEACHERS,load
from ballot_inputs import digest
from ballot_learn import METHODS,RULES,catalog,learn,receipts,start,window
from open_decoder import BASE


def read(name):
    return json.loads((BASE/("ballot_"+name+".json")).read_bytes())


def fit():
    return start(*(BASE/("ballot_"+f+".json") for f in ("s","q","ledger")))


class Test(unittest.TestCase):
    def test_summaries(self):
        items,plans,out = fit()
        bench = read("analysis")
        replay = read("replay")
        self.assertEqual([out["upstream"],digest(plans)],[replay["upstream"],replay["plans"]])
        n = 0
        for src in RULES:
            for d in (bench,out):
                self.assertLess(d["sources"][src].pop("max_error"),1e-8)
            row = out["sources"][src]
            actual = replay["records"][src]
            self.assertEqual(actual["prefix"],row["prefix"][:3])
            n += actual["prefix"][0]
            for arm in METHODS:
                stats = row["arms"][arm]
                self.assertEqual(actual[arm],[stats[x][:3] for x in ("probe","held")])
                n += sum(a[0] for a in actual[arm])
        self.assertEqual(n,6220)
        for k in TEACHERS:
            for d in (out,bench):
                self.assertLess(d["withdrawals"][k].pop("error"),1e-8)
        self.assertEqual(out,bench)
        self.assertFalse(out["passes"])
        self.assertEqual(plans["first"],plans["q"])
        self.assertEqual(plans["s"],plans["empty"])

    def test_late_change(self):
        _,x = catalog()
        z = dict(s=[None]*64,q=[None]*64)
        _,first,_ = learn(x,window(z,"first",None))
        z["q"][40] = "C"
        _,second,m = learn(x,window(z,"first",None))
        self.assertEqual(first[:41],second[:41])
        self.assertEqual(m["accepted"],[40])
        z["s"][40] = "C"
        self.assertEqual(list(window(z,"first",None)).count("C"),1)
        z["s"][40] = "D"
        with self.assertRaises(ValueError):
            list(window(z,"first",None))
        with self.assertRaises(ValueError):
            list(window(z,"q",["A"]*64))
        z["q"].append("A")
        with self.assertRaises(ValueError):
            list(window(z,"s",None))

    def test_scope(self):
        src = load(BASE/"ballot_s.json",BASE/"ballot_q.json")
        accepted = receipts(src,read("ledger"))
        self.assertTrue(all(len(a)==64 for a in accepted.values()))
        self.assertEqual(sum(v is not None for v in accepted["q"]),5)
        r = deepcopy(read("ledger"))
        r["models"]["q"]["arms"]["paired"]["sdk"]["train"][1] += 1
        with self.assertRaises(ValueError):
            receipts(src,r)
