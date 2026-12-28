import json
from copy import deepcopy
from math import fsum
from pathlib import Path
from random import Random
import unittest

from block_calibration import half,project
from block_report import report
from block_sources import examples,normalized,prefix,synthetic,trajectory
from block_trial import backoff,table_task
from massive_panel import digest

HERE=Path(__file__).resolve().parent


class Trials(unittest.TestCase):
    def test_independent_starts(self):
        for i in range(24):
            initial,rows,laws=synthetic(i)
            self.assertEqual(len(set(rows)),64)
            for k,law in laws.items():
                f=table_task(i,k)
                self.assertEqual(f.w,initial)
                self.assertEqual(len(f.lessons),48)
                test,runs=f.tests[k]
                self.assertEqual(len(runs),16)
                self.assertEqual(set((a,b) for a,b,y in f.lessons),set(rows[:48]))
                self.assertEqual(set((a,b) for a,b,y in test),set(rows[48:]))
                for (a,b,y),(p,seq) in zip(test,runs,strict=True):
                    self.assertEqual((p,seq[0]),((a,b),y))
                    self.assertEqual(seq,trajectory(law,p,16))
        with self.assertRaises(ValueError):
            synthetic(24)

    def test_counts(self):
        task=table_task(7,"cp")
        predict=backoff(task)
        for a,b,y in task.lessons:
            self.assertEqual(predict(a,b)[y],1)
        for a,b,y in task.tests["cp"][0]:
            values=[j for _,i,j in task.lessons if i==b]
            self.assertEqual(predict(a,b),[values.count(k)/len(values) for k in range(8)])

    def test_text_boundaries(self):
        self.assertEqual(normalized("  A–Ｂ 23 á…ß  "),"a b a")
        self.assertEqual(examples("a z"),((0,0,2),(0,2,1),(2,1,27),(1,27,0)))
        self.assertEqual(prefix(["a"*8191,"y"],2),["a"*8191])
        self.assertEqual(prefix(["a"*8192,"y"],2),[])
        panel=json.loads((HERE/"block_inputs.json").read_bytes())
        for lang,z in panel["test"].items():
            self.assertEqual(z["rows"]+sum(panel["removed"][lang].values()),panel["selected"])

    def test_projection_bound(self):
        rng=Random(52827074)
        for x in [[1,1,1],[-40.,2.,2.],[0.,0.,-3.]]+[
                [rng.uniform(-100,100) for _ in range(n)] for n in range(2,65)]:
            p=project(x)
            self.assertAlmostEqual(fsum(p),1)
            self.assertGreaterEqual(min(p),0)
            self.assertEqual(x.index(max(x)),p.index(max(p)))
            residual=fsum((a-b)**2 for a,b in zip(x,p,strict=True))/2
            for y in range(len(x)):
                self.assertGreaterEqual(half(x,y)+1.e-9,half(p,y)+residual)
        for x in [[],[float("nan")],[float("inf")]]:
            with self.assertRaises(ValueError):
                project(x)

    def test_unmodified_records(self):
        diag=json.loads((HERE/"block_calibration.json").read_bytes())
        for name in ("cp","random"):
            doc=json.loads((HERE/f"block_{name}.json").read_bytes())
            self.assertEqual(doc,report(doc["records"],name))
            for record in doc["records"]:
                task=table_task(record["seed"],name)
                self.assertEqual(record["lessons"],digest(task.lessons))
            outcome=doc["summary"][name]
            self.assertFalse(outcome["primary"]["passed"])
            for arm,z in diag[name].items():
                raw=outcome["results"][arm]
                self.assertAlmostEqual(z["all"]["raw_sum"],raw["rows"]*raw["loss"])
                self.assertEqual(z["hit"]["n"],raw["hits"])
            rows=doc["records"]
            with self.assertRaises(ValueError):
                report(rows[:-1],name)
            bad=deepcopy(rows)
            bad[0]["values"]["edit8"]["test"][name]["exact"]=17
            with self.assertRaises(ValueError):
                report(bad,name)
            bad=deepcopy(rows)
            bad[0]["ns"]["bp32"]=1
            with self.assertRaises(ValueError):
                report(bad,name)
            bad=deepcopy(rows)
            bad[0]["values"].pop("bp32")
            bad[0]["ns"].pop("bp32")
            bad[0]["values"]["bp_failure"]=dict(epoch=31,status=3)
            check=report(bad,name)["summary"][name]["primary"]
            self.assertFalse(check["complete"] or check["passed"])


if __name__=="__main__":
    unittest.main()
