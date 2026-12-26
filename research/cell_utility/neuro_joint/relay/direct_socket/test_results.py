from hashlib import sha256
import json
from unittest import TestCase

from ..direct_shards.wire import N
from ..transport.frames import HEADER
from .report import HERE,costs,report
from .wire import ACK,BILL,METHODS,REPEATS,TERMINAL,plan
from .worker import STATS


def load(name):
    return json.loads((HERE/name).read_text())


class Evidence(TestCase):
    def test_bills(self):
        data = load("results.json")
        prior = load("../direct_word/results.json")["panels"]
        self.assertEqual(data["source"],load("source.json"))
        for key,h in data["source"]["code"].items():
            self.assertEqual(h,sha256((HERE/key).read_bytes()).hexdigest())
        self.assertEqual(data["versions"],24*len(METHODS)*(REPEATS+1))
        self.assertEqual(set(data["panels"]),set(prior))
        for k,v in data["panels"].items():
            steps,legacy = plan(v["cap"])
            self.assertEqual((steps,legacy),(prior[k]["steps"],prior[k]["spent"]))
            self.assertEqual(v["by_operation"][str(ACK)],TERMINAL)
            self.assertEqual(sum(v["by_operation"].values()),legacy+TERMINAL)
            self.assertEqual(v["frames"]["legacy"],legacy)
            self.assertEqual(v["frames"]["terminal"],TERMINAL)
            self.assertEqual(v["frames"]["client_confirmation"],HEADER.size+1)
            body = STATS.size+steps+4*N*(steps+1)
            self.assertEqual(v["frames"]["audit"],8*(2*HEADER.size+body)+14*(BILL.size+32))
            self.assertEqual(v["frames"]["total"],sum(t for op,t in v["frames"].items() if op!="total"))
            self.assertEqual(v["usage"]["inline"],v["usage"]["c"])
            self.assertEqual(v["usage"]["inline"]["forward"],steps*24)
            self.assertEqual(v["usage"]["inline"]["backward"],steps*8)
            self.assertFalse(any(v["usage"]["integer"].values()))
        totals = costs(data)
        self.assertEqual((totals["steps"],totals["training"],totals["cap"]),(67,580783,632476))
        self.assertEqual(totals["total"],65220852)

    def test_clocks(self):
        for filename in ("timing.json","timing_repeat.json"):
            clock = load(filename)
            self.assertEqual(set(clock["panels"]),set(load("results.json")["panels"]))
            for p in clock["panels"].values():
                self.assertEqual(set(p["runs"]),set(METHODS))
                for mode,runs in p["runs"].items():
                    self.assertEqual(len(runs),REPEATS+1)
                    for r in runs:
                        self.assertEqual(len(r["workers"]),8)
                        self.assertEqual(r["confirmed"],r["pack"]+r["send"]+r["wait"])
                        self.assertEqual(r["total"],r["confirmed"]+r["audit"]+r["verify"])
                        for w in r["workers"]:
                            self.assertGreater(w["training_cpu"],0)
                            self.assertEqual(w["kernel"]>0,mode!="integer")
            summary = report(clock)
            self.assertGreater(summary["total"],summary["projection"]+summary["reference"])
