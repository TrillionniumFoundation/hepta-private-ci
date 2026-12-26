import json
from unittest import TestCase

from .lock import HERE,PRIOR
from .protocol import MODES


class Report(TestCase):
    def test_sessions(self):
        report = json.loads((HERE/"results.json").read_text())
        source = json.loads((HERE/"frozen.json").read_text())
        old = json.loads((PRIOR/"results.json").read_text())
        fitted = json.loads((PRIOR/"frozen.json").read_text())
        self.assertEqual(report["stamp"],source["previous"])
        self.assertEqual(report["trials"],54)
        self.assertEqual(report["requests"],1485)
        self.assertEqual(report["handshakes"],dict(launch=160,shutdown=320))
        for key,panel in report["panels"].items():
            self.assertEqual(set(panel["arms"]),set(MODES))
            original = old["panels"][key]["quantized"]["24"]
            for mode,v in panel["arms"].items():
                t = v["train"]
                self.assertEqual(t["remote"],fitted["panels"][key]["bytes"][mode])
                self.assertEqual(t["diagnostic"],2596)
                self.assertEqual(t["distribution"],0 if mode=="raw" else 1400)
                self.assertEqual(t["total"],sum(n for k,n in t.items() if k!="total"))
                self.assertEqual(v["inference"],original["central" if mode=="raw" else "distributed"])
                self.assertEqual(v["integer_audit"],40+8*v["steps"])
                if mode!="model":
                    self.assertEqual(v["scores"],original["scores"])
        timing = json.loads((HERE/"timing.json").read_text())
        for mode in MODES:
            sessions = timing["times"][mode]
            self.assertEqual(len(sessions),18)
            self.assertEqual(sum(len(v["calls"]) for v in sessions),495)
            for row in sessions:
                self.assertEqual(sum(row["calls"]),row["service"])
                self.assertEqual(row["combined"],row["train"]+row["service"]+row["audit"])
