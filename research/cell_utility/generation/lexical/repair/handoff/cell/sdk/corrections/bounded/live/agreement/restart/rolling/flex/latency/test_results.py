import copy
import json
from pathlib import Path
from statistics import median
import unittest

from .summary import summary


class Trace(unittest.TestCase):
    def setUp(self):
        self.data = json.loads((Path(__file__).parent/"results.json").read_text())
        self.report = summary(self.data)

    def test_equal_results_and_prices(self):
        for entry in self.data["folds"]:
            client = entry["client"]
            self.assertEqual(client["learned"],"DS")
            for kind,n in (("normal",7),("waited",3)):
                panel = client[kind]
                for name,attempts in panel.items():
                    self.assertEqual(len(attempts),n)
                    for trial in attempts:
                        for length,mark in trial.items():
                            other = panel["compact"][0][length]
                            if name!="fixed":
                                self.assertEqual(mark["requests"],other["requests"])
                                self.assertEqual(mark["early"],other["early"])
                            baseline = client["normal"][name][0][length]
                            self.assertEqual(mark["requests"],baseline["requests"])
                            self.assertEqual(mark["early"],baseline["early"])
                            self.assertGreaterEqual(mark["requests"],int(length))
                            self.assertLessEqual(mark["requests"],3*int(length))
                            if kind=="waited":
                                self.assertGreaterEqual(mark["ns"],20_000_000*mark["requests"])
            compact = client["gate"]["compact"]
            full = client["gate"]["full"]
            self.assertEqual(compact["usage"]["full"],4)
            self.assertEqual(compact["usage"]["equal"],4*compact["usage"]["selected"])
            self.assertEqual(full["usage"]["full"],4*(1+full["usage"]["selected"]))
            self.assertEqual(compact["usage"]["fallback"],1)
            self.assertEqual(full["usage"]["fallback"],1)
            self.assertEqual(full["start"]["saved"],0)

    def test_independent_pairing(self):
        for label,panels in self.report["combined"].items():
            for n,branches in panels.items():
                for name,record in branches.items():
                    differences = []
                    for trials in zip(*(entry["client"][label]["compact"] for entry in self.data["folds"])):
                        index = len(differences)
                        lhs = sum(t[n]["ns"] for t in trials)
                        rhs = sum(e["client"][label][name][index][n]["ns"] for e in self.data["folds"])
                        differences.append(lhs-rhs)
                    self.assertEqual(median(differences),record["warm"])
                    if record["saved"]<=0:
                        self.assertIsNone(record["required_ns"])

    def test_control_rejection(self):
        broken = copy.deepcopy(self.data)
        broken["folds"][0]["client"]["controls"]["duplicate"] = False
        with self.assertRaises(ValueError):
            summary(broken)
