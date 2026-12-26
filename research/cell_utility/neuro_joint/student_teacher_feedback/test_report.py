from fractions import Fraction as F
from hashlib import sha256
import json
from unittest import TestCase

from . import evaluate as e


class Audit(TestCase):
    def test_feedback(self):
        raw = (e.t.HERE/"selection.json").read_bytes()
        selection = json.loads(raw)
        self.assertTrue(selection["consistent"])
        for file,key in (("seed.txt","seed"),("lock.json","lock")):
            self.assertEqual(sha256((e.t.HERE/file).read_bytes()).hexdigest(),selection[key])
        for records in selection["trials"].values():
            self.assertEqual(len(records),16)
            for stream in records:
                self.assertEqual(set(stream),set(map(str,e.t.STEPS)))
                for count,row in stream.items():
                    n = int(count)
                    self.assertIn(row["empirical"],range(126))
                    self.assertIn(row["control"],range(126,132))
                    self.assertEqual(row["probe"]["correct"],row["all_bits"]["correct"])
                    self.assertLessEqual(row["probe"]["bits"],row["all_bits"]["bits"])
                    self.assertEqual(row["all_bits"]["bits"],4*n)
                    for k in ("probe","all_bits"):
                        trial = row[k]
                        self.assertEqual(trial["reads"],3*n)
                        self.assertEqual(trial["points"],100*trial["correct"]-2*trial["reads"]-trial["bits"])

    def test_exact(self):
        out = json.loads((e.t.HERE/"results.json").read_bytes())
        self.assertEqual(out["training"],sha256((e.t.HERE/"selection.json").read_bytes()).hexdigest())
        self.assertEqual(out["recovered"],all(r["recovered"] for r in out["results"].values()))
        for result in out["results"].values():
            upper = F(result["oracle"]["net"])
            for score in result["scores"].values():
                self.assertLessEqual(F(score["net"]),upper)
                self.assertEqual(F(score["net"]),F(score["correct"])-F(score["reads"])/50-
                                 (F(score["query"])+F(score["items"]))/100)
            end = result["checkpoints"]["2048"]["empirical"]
            self.assertEqual(result["recovered"],F(end["gap"])<=F(1,1000) and F(end["over_rule"])>=0)
            for key,ledger in result["billing"].items():
                deficit = F(ledger["probe_loss"])
                gain = F(ledger["future_gain"])
                for horizon,delta in ledger["cumulative"].items():
                    self.assertEqual(F(delta),int(horizon)*gain-deficit)
                paid = ledger["strict_payback"]
                if paid is None:
                    self.assertLessEqual(gain,0)
                    self.assertGreaterEqual(deficit,0)
                else:
                    self.assertGreater(paid*gain,deficit)
                    if paid:
                        self.assertLessEqual((paid-1)*gain,deficit)
