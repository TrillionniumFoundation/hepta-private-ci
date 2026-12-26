from hashlib import sha256
import json
from pathlib import Path
from unittest import TestCase

from .bench import METHODS
from .report import report,summary


HERE = Path(__file__).resolve().parent


def load(folder,name):
    return json.loads((folder/name).read_text())


def matched(test,folder,methods,word=False):
    dataset = load(folder,"results.json")
    locked = load(folder,"source.json")
    test.assertEqual(locked,dataset["source"])
    for f,h in locked["code"].items():
        test.assertEqual(sha256((folder/f).read_bytes()).hexdigest(),h)
    old = load(folder,"../direct_native/results.json")
    test.assertEqual(dataset["repeats"],old["repeats"])
    test.assertEqual(set(dataset["panels"]),set(old["panels"]))
    for k,panel in dataset["panels"].items():
        baseline = old["panels"][k]
        for tag in ("cap","steps","accepted","spent","gap"):
            test.assertEqual(panel[tag],baseline[tag])
        test.assertTrue(1<=panel["min_owner"]<=panel["max_owner"]<=512)
        rows = panel["methods"]
        test.assertEqual(set(rows),set(methods))
        for name,row in rows.items():
            for field in ("residuals","gradients"):
                test.assertEqual(row[field],baseline["methods"]["hia"][field])
            test.assertGreater(row["matrix_bytes"],0)
            if name=="integer":
                test.assertEqual(row["cost"],{})
            else:
                test.assertEqual(row["cost"],baseline["methods"]["hia"]["cost"])
                test.assertGreater(row["matrix_bytes"],row["cost"]["retained_bytes"])
            if name.startswith("packed_"):
                test.assertEqual(row,rows["packed_c"])
            if word:
                previous = load(folder,"../direct_packed/results.json")["panels"][k]
                ref = previous["methods"].get(name,previous["methods"]["packed_hia"])
                test.assertEqual(row,ref)
    test.assertEqual(set(summary(folder,methods)["matrix_bytes"]),set(methods))


def timings(test,folder,methods,word=False):
    for filename in ("timing.json","timing_repeat.json"):
        log = load(folder,filename)
        test.assertEqual(set(log["panels"]),set(load(folder,"results.json")["panels"]))
        test.assertGreater(log["total"],log["projection"]+log["binding"])
        for panels in log["panels"].values():
            test.assertEqual(set(panels),set(methods))
            for m,arm in panels.items():
                test.assertEqual(len(arm["pairs"]),3)
                for pair in arm["pairs"]:
                    cold = pair["cold"]
                    test.assertEqual(cold["standalone"],cold["training"]+cold["preparation"])
                    if m.startswith("packed_"):
                        test.assertLessEqual(cold["stages"]["conversion"],cold["preparation"])
                    for row in pair.values():
                        test.assertEqual(row["training"],row["initial"]+row["engine"])
                        test.assertGreaterEqual(row["with_audit"],row["independent"]+row["training"])
                        if word:
                            test.assertGreater(row["cpu_with_audit"],0)
                        if m!="integer":
                            test.assertGreater(row["stages"]["native"],0)
        emitted = report(folder/filename,methods)
        for k in ("cold","reused"):
            test.assertEqual(len(emitted[k]["wall_ratio"]),10)
            test.assertEqual(len(emitted[k]["cpu_ratio"]),10 if word else 0)


class Evidence(TestCase):
    def test_source_and_panels(self):
        matched(self,HERE,METHODS)
        prior = load(HERE,"../direct_native/source.json")
        source = load(HERE,"source.json")
        self.assertEqual(source["prior"],prior)
        self.assertEqual(source["probes"]["c"],source["probes"]["hia"])
        self.assertEqual(source["probes"]["c"]["old_stopped"],[0,513])

    def test_clocks(self):
        timings(self,HERE,METHODS)
