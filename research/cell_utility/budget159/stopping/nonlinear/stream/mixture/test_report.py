from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path
import unittest

HERE = Path(__file__).resolve().parent


class Archive(unittest.TestCase):
    def test_recompute(self):
        selected = (HERE/"mixture.json").read_bytes()
        lock = json.loads(selected)
        panel = json.loads((HERE/"mixture_eval.json").read_bytes())
        self.assertEqual(panel["selection"], sha256(selected).hexdigest())
        for name, digest in lock["sources"].items():
            self.assertEqual(sha256((HERE/name).read_bytes()).hexdigest(), digest)
        failures, overlap, passes = set(), 0, set()
        for domain in ("airline", "retail"):
            self.assertEqual(len(panel[domain]), 6)
            for model, row in panel[domain].items():
                key = domain, model
                train = lock[domain][model]
                self.assertEqual(row["chosen"], train["chosen"])
                t = F(row["chosen"])
                self.assertTrue(0 < t <= 1)
                a, b, c = map(F, train["gains"])
                self.assertTrue(min(a,b)>=0 and c>0)
                gains = []
                for source in ("claude","gpt","mini","o4"):
                    scores = row["paired"][source]
                    tasks = scores["tasks"]
                    self.assertEqual(len(tasks), len({r[0] for r in tasks}))
                    g = sum(F(h,n) for _,h,n in tasks)/len(tasks)
                    self.assertEqual(g, F(scores["exact"]))
                    gains.append(g)
                self.assertEqual(list(map(str,gains)), row["gains"])
                a,b,c,d = gains
                self.assertEqual(row["pass"], min(a+b,d)>=0 and c>0)
                self.assertEqual(row["strict"], min(a,b,d)>=0 and c>0)
                for kind in ("possible","individual","overlap"):
                    summary = row[kind]
                    self.assertEqual(summary["any"], summary["open"]+summary["endpoints"]>0)
                    self.assertEqual(summary["open"]>0, F(summary["width"])>0)
                    self.assertTrue(0<=F(summary["width"])<=F(row["possible"]["width"])<=1)
                if row["pass"]:
                    self.assertTrue(row["overlap"]["any"] and row["strict"])
                    passes.add(key)
                if not row["possible"]["any"]:
                    failures.add(key)
                overlap += row["overlap"]["any"]
        self.assertEqual(passes, {("airline","full_memory")})
        self.assertEqual(failures, {(d,mode+"_"+rep) for d,rep in
                                    (("airline","linear"),("retail","memory"))
                                    for mode in ("full","restricted")})
        self.assertEqual(overlap, 7)
