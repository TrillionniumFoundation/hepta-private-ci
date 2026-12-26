"""Audit matched budget, communication, timing, and aggregate transfer controls."""
import json
from pathlib import Path
import unittest

import numpy as np

from .explore import BENCH,STEPS,LAYOUTS,CAPS,REPEATS
from .jobs import FRAME,SAMPLE,PARAMETERS,SCALAR

HERE = Path(__file__).resolve().parent


def performance(lock,profile):
    ends = profile["workers"]
    matched = [name for name,sizes in lock["first_fit_sizes"].items() if all(sizes)]
    result = dict(both_nonempty=len(matched),whole_wall=profile["elapsed_ns"],
                  all_binary_bytes=sum(t["received"] for t in ends),
                  excluding_profiles=sum(lock["data_bytes_before_timing"]))
    for method in ("one_pass",*map(str,STEPS)):
        cpu,wall = [],[]
        for name in matched:
            left,right = [e["fit_ns"][name][method] for e in ends]
            cpu.append(left[0]+right[0])
            wall.append(max(left[1],right[1]))
        result[method] = dict(cpu_ns=int(np.median(cpu)),max_local_wall_ns=int(np.median(wall)))
    return result


class Tests(unittest.TestCase):
    def setUp(self):
        self.lock = json.loads((HERE/"lock.json").read_text())
        self.profile = json.loads((HERE/"runtime.json").read_text())
        self.results = json.loads((HERE/"results.json").read_text())

    def test_pipe_lengths(self):
        records = REPEATS*len(CAPS)*len(LAYOUTS)
        for i,t in enumerate(self.profile["workers"]):
            sizes = self.lock["first_fit_sizes"]
            fitted = sum(v[i]>0 for v in sizes.values())
            payload = records*(FRAME.size+21+SAMPLE.size)
            payload += (len(sizes)*(FRAME.size+22)+fitted*PARAMETERS*SCALAR.itemsize)*len(STEPS)
            self.assertEqual(payload,self.lock["data_bytes_before_timing"][i])
            self.assertEqual(t["received"],payload+FRAME.size+t["profile_bytes"])
            self.assertEqual(t["frames"],records+len(sizes)*len(STEPS)+1)
            for name,cost in t["fit_ns"].items():
                for j in (0,1):
                    values = [cost[str(k)][j] for k in STEPS]
                    self.assertEqual(sorted(values),values)
        self.assertEqual(len(self.lock["first_fit_sizes"]),2*len(BENCH))
        for k in CAPS:
            b = self.lock["budgets"][str(k)]
            self.assertEqual(b["checks"]+b["writes"]+b["reads"],b["requests"])
            self.assertEqual(b["requests"],82*(3*k-6))

    def test_replay_accounting(self):
        self.assertEqual(self.results["inventory"]["training_overlap"],0)
        for key,expected in (("mms",160),("home_speed",11),("away_speed",12)):
            panel = self.results["panels"][key]
            self.assertEqual(panel["n"],expected)
            for item in panel["methods"].values():
                self.assertEqual(item["accepted"]["mean"]+item["rejected"]["mean"],expected)
                self.assertLessEqual(item["passed"]["high"],expected)
                self.assertEqual(item["calls"]["mean"],
                                 item["reads"]+item["accepted"]["mean"]+item["writes"]["mean"])
                self.assertEqual(item["mean_calls"],item["calls"]["mean"]/expected)
            for rows in panel["neural"].values():
                for tag,rec in rows.items():
                    self.assertEqual(rec["accepted"]+rec["rejected"],expected)
                    self.assertEqual(rec["reads"]+rec["writes"]+rec["checks"],rec["calls"])
            for k in CAPS:
                def mean(name):
                    return panel["methods"][name+str(k)]["passed"]["mean"]
                active = mean("AGC")+mean("ACG")
                diff = panel["doubled_gain"][str(k)]
                for label in ("CC","AUU","UU","BB","UV"):
                    self.assertEqual(active-2*mean(label),diff[label]["mean"])
                self.assertEqual(active-mean("GC")-mean("CG"),diff["fixed_mixed"]["mean"])
                for row in diff.values():
                    self.assertEqual(row["wins"]+row["ties"]+row["losses"],REPEATS)


if __name__=="__main__":
    summary = json.loads((HERE/"lock.json").read_text())
    profile = json.loads((HERE/"runtime.json").read_text())
    print(json.dumps(performance(summary,profile),indent=2,sort_keys=True))
