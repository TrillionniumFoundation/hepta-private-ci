"""Verify all public bindings, calibration boundaries and per-cohort action strings."""
from copy import deepcopy
import json
import unittest

from open_decoder import BASE,require
from open_tasks import LETTERS
from three_audit import accepted,read
from three_learn import LABELS,MODES,main
from three_panel import ARMS,TEACHERS,digest


def doc(name):
    return json.loads((BASE/("three_"+name+".json")).read_bytes())


def validate(observed,expected,replay,plans,compact):
    require(replay["plans"]==expected["plans"]==digest(plans) and
            replay["source"]==expected["source"],"binding")
    total = 0
    for label in LABELS:
        a = expected["methods"][label]
        for item in (a,observed["methods"][label]):
            require(0<=item.pop("error")<1e-8,"prefix agreement")
            for removed in item.get("removal",{}).values():
                require(0<=removed.pop("err")<1e-8,"withdrawal")
        results = replay["records"][label]
        require(results["early"]==a["training"][:3],"online")
        for k in MODES:
            require(a[k]["overall"][:3]==results[k],"test execution")
        total += sum(v[0] for v in results.values())
        row = compact[label]
        for name in ("early",*MODES):
            text = row[name]
            require(type(text) is str and all(c in "0123456789abcdef" for c in text),"nibbles")
            calls = ["".join(l for j,l in enumerate(LETTERS[:4]) if int(c,16)>>j&1) for c in text]
            require(calls==plans[label][name],"decision reconstruction")
    require(observed==expected and total==10368,"receipts")


class Checks(unittest.TestCase):
    def test_teacher(self):
        r = doc("ledger")
        logs = accepted(read(BASE),r)
        n = 0
        for j,k in enumerate(TEACHERS):
            self.assertEqual(sum(bool(v) for v in logs[k]),r["train"]["unions"][1<<j])
            for mode in ARMS:
                n += sum(x[0] for x in r["methods"][k]["arms"][mode]["sdk"].values())
        self.assertEqual(n,2688)
        for name,n in (("train",128),("held",512)):
            x = r[name]
            self.assertEqual(sum(x["patterns"]),n)
            for i in range(8):
                self.assertEqual(x["unions"][i],sum(v for j,v in enumerate(x["patterns"]) if i&j))

    def test_each_plan(self):
        _,plans,expected = main(BASE)
        stored = doc("summary")
        sdk = doc("replay")
        compact = doc("outputs")
        validate(deepcopy(stored),deepcopy(expected),sdk,plans,compact)
        bad = deepcopy(compact)
        t = bad["7"]["ridge"]
        bad["7"]["ridge"] = t[:-1]+format(int(t[-1],16)^1,"x")
        with self.assertRaises(ValueError):
            validate(stored,expected,sdk,plans,bad)

    def test_stale(self):
        inputs = read(BASE)
        r = doc("ledger")
        x = deepcopy(inputs)
        x["m"]["margins"][64][0] += 1
        with self.assertRaises(ValueError):
            accepted(x,r)
        r["methods"]["q"]["arms"]["tool"]["sdk"]["train"][1] += 1
        with self.assertRaises(ValueError):
            accepted(inputs,r)
