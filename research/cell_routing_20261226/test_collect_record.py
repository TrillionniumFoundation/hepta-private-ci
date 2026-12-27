"""Reconstruct every public peer frame from the same source rows, then check the reports."""
from copy import deepcopy
from hashlib import sha256
import json
import unittest

from collect_audit import central,combined
from collect_inputs import fixtures
from collect_peer import encode,members
from collect_stats import ORDER,digest,need
from open_decoder import BASE


def read(name):
    return json.loads((BASE/("collect_"+name+".json")).read_bytes())


def reports():
    return [entry for tag in ("solo","pair","global") for entry in read(tag)]


def verify(records):
    queries,parts = fixtures(BASE)
    need(len(records)==12 and all(p["scope"]==parts[0]["scope"] for p in parts),"fixture")
    scope = digest(parts[0]["scope"])
    known = {}
    for j in range(3):
        for i in range(4):
            report = records[4*j+i]
            need((report["rank"],report["stage"],report["scope"])==(i,j,scope),"route")
            need(report["inbound"]==[records[4*k+(i^(1<<k))]["packet"] for k in range(j)],
                 "inbound packet")
            need(report["first"] is True and report["native"]==[16,10,1] and
                 len(report["timing"])==j and report["elapsed"]>0,"operation")
            bits = members(i,j)
            if bits not in known:
                subset = [r for k in range(4) if bits>>k&1 for r in parts[k]["rows"]]
                known[bits] = [central(subset,queries,task) for task in ORDER]
            statistics = []
            for task,(values,count,solution,plan),row in zip(ORDER,known[bits],report["estimators"],strict=True):
                statistics.append(values)
                need(task==(row["view"],row["epoch"]) and count==row["n"] and solution==row["solution"]
                     and plan==row["actions"],"decisions")
            wire = encode(i,j,scope,statistics)
            need(sha256(wire).hexdigest()==report["packet"] and
                 digest(statistics)==report["statistics"],"numeric frame")
    return known


class Tests(unittest.TestCase):
    def test_regenerate(self):
        rows = reports()
        found = verify(rows)
        self.assertEqual(set(found),{1,2,4,8,3,12,15})
        self.assertEqual([v[1] for v in found[15]],[36,83,45]*2)

    def test_outputs(self):
        plans,summary = combined(reports())
        self.assertEqual(plans,read("plans"))
        self.assertEqual(summary,read("report"))
        actual = read("sdk")
        self.assertEqual(actual["report"],digest(summary))
        self.assertEqual(actual["plans"],digest(plans))
        self.assertEqual(set(actual["observations"]),set(plans))
        total = 0
        for name,v in actual["observations"].items():
            j,k = name.split("_",1)
            self.assertEqual(v,summary["results"][j][k]["counts"][:3])
            total += v[0]
        self.assertEqual(total,9216)

    def test_damage(self):
        rows = reports()
        changed = deepcopy(rows)
        changed[0]["estimators"][0]["solution"] = "0"*64
        with self.assertRaises(ValueError):
            verify(changed)
        rows[0]["rank"] = 1
        with self.assertRaises(ValueError):
            verify(rows)
