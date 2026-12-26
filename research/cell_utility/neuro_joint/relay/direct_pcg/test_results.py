import json
from unittest import TestCase

from prefix import DOMAINS
from ..teacher_transfer.streams import ARMS,TEACHERS
from .lock import HERE
from .scoring import summary
from .solver import METHODS,PRIMARY
from .wire import Channel,VALIDATION


class Verified(TestCase):
    def test_certificates(self):
        frozen = json.loads((HERE/"frozen.json").read_text())
        self.assertEqual(frozen["source"],json.loads((HERE/"source.json").read_text()))
        self.assertEqual(len(frozen["panels"]),24)
        for variants in frozen["panels"].values():
            self.assertEqual(set(variants),set(METHODS))
            for name,s in variants.items():
                k,d,w = METHODS[name]
                c = Channel(s["cap"],k,d)
                self.assertEqual(s["capacity"],c.rounds)
                self.assertLessEqual(s["rounds"],c.rounds)
                if s["stop"]=="budget":
                    self.assertEqual(s["rounds"],s["iterations"]+int(w))
                    self.assertEqual(s["rounds"],c.rounds)
                self.assertEqual(s["spent"],sum(s["charges"].values()))
                self.assertEqual(s["spent"],s["rounds"]*c.round+c.initial+VALIDATION)
                self.assertLessEqual(s["spent"],s["cap"])
                cert = s["certificate"]
                self.assertLessEqual(s["distance"],cert["coefficients"]+1e-10)
                self.assertLessEqual(s["measured_gap"],cert["objective"]+1e-10)
                self.assertLessEqual(cert["residual"]/4,cert["coefficients"]+1e-10)

    def test_metrics(self):
        report = json.loads((HERE/"results.json").read_text())
        frozen = json.loads((HERE/"frozen.json").read_text())
        self.assertEqual(report["stamp"],frozen["stamp"])
        self.assertEqual(report["primary"],PRIMARY)
        # The JSON file is sorted alphabetically. Restore the original reduction
        # order to reproduce the binary64 mean exactly rather than changing tolerances.
        keys = [f"{d}_{t}_{a}" for d in DOMAINS for t in TEACHERS for a in ARMS]
        ordered = {k:report["panels"][k] for k in keys}
        self.assertEqual(set(keys),set(report["panels"]))
        for k,flag in (("all_arms",False),("mixtures",True)):
            for name in METHODS:
                self.assertEqual(report[k][name],summary(ordered,name,flag))
        for v in report["panels"].values():
            for row in v["variants"].values():
                self.assertLessEqual(row["flips"],v["rows"])
                self.assertTrue(0.<=row["hit"]<=1.)
                self.assertLessEqual(abs(row["brier"]-v["center"]["brier"]),2.*row["absolute"]+1e-10)
