from hashlib import sha256
import json
from unittest import TestCase

from ..direct_socket.wire import TERMINAL
from ..direct_stream.protocol import SCHEDULE
from .lock import HERE
from .metric import MODES,PRIMARY
from .report import costs,elapsed,quality
from .schedule import FIELDS,REGIMES


def read(name):
    return json.loads((HERE/name).read_text())


class Sweep(TestCase):
    def test_ledger(self):
        results = read("results.json")
        previous = read("../direct_lexical/results.json")
        self.assertEqual(results["source"],read("source.json"))
        self.assertEqual(results["fields"],list(FIELDS))
        for name,h in results["source"]["code"].items():
            self.assertEqual(h,sha256((HERE/name).read_bytes()).hexdigest())
        panels = results["panels"]
        self.assertEqual(set(panels),set(previous["panels"]))
        for key,panel in panels.items():
            for mode,old in (("isotropic","isotropic"),("diagonal","root")):
                prior = previous["panels"][key]["variants"]["first16_b4_"+old]
                for subset in ("all","later"):
                    self.assertEqual(panel["natural"][0]["methods"][mode][subset],prior[subset])
            for regime in REGIMES:
                self.assertEqual(len(panel[regime]),8)
                for i,case in enumerate(panel[regime]):
                    actual = virtual = steps = 0
                    self.assertEqual(set(case["methods"]),set(MODES))
                    self.assertEqual(len(case["ledger"]),4)
                    for j,record in enumerate(case["ledger"]):
                        credit,quote,spent,a,v,take,pending,barrier,own = record
                        self.assertEqual(own,panel["natural"][i]["ledger"][j][0])
                        self.assertEqual(take,int(virtual+credit>=barrier))
                        self.assertEqual(pending==0,bool(take))
                        self.assertEqual(spent,quote if take else SCHEDULE)
                        self.assertEqual(a,actual+credit-spent)
                        self.assertEqual(v,virtual+credit-(barrier if take else SCHEDULE))
                        self.assertTrue(a>=v>=0)
                        if regime=="natural":
                            self.assertEqual(credit,own)
                            self.assertEqual(barrier,quote)
                        else:
                            self.assertEqual(credit,min(r["ledger"][j][8] for r in panel[regime]))
                            self.assertEqual(barrier,max(r["ledger"][j][1] for r in panel[regime]))
                            self.assertEqual(take,panel[regime][0]["ledger"][j][5])
                        actual,virtual,steps = a,v,steps+take
                    self.assertEqual(case["cost"].get("ack",0),TERMINAL*steps)
                    self.assertEqual(sum(case["cost"].values()),sum(r[2] for r in case["ledger"]))
                    for mode,values in case["methods"].items():
                        if steps:
                            self.assertLess(values["audit"]["equation"][1],1.e-8)
                            self.assertGreaterEqual(values["audit"]["gap"][0],0.)
                        for subset in ("all","later"):
                            for group in values[subset].values():
                                self.assertTrue(all(0.<=x<=1. for x in group.values()))
        for regime in REGIMES:
            total,roots = costs(panels.values(),regime)
            self.assertEqual(total["active"]+total["stale"],384)
            self.assertEqual(total["paid"]+total["actual_balance"],total["credit"])
            self.assertEqual(len(quality(panels.values(),regime)[PRIMARY]["per_root"]),8)

    def test_clocks(self):
        data = read("results.json")
        for name in ("timing.json","timing_repeat.json"):
            clock = read(name)
            self.assertEqual(set(clock["panels"]),set(data["panels"]))
            for k,both in clock["panels"].items():
                self.assertEqual(set(both),set(REGIMES))
                for regime,log in both.items():
                    self.assertEqual(len(log["roots"]),8)
                    for root in log["roots"]:
                        self.assertEqual(set(root["methods"]),set(MODES))
                        for r in root["methods"].values():
                            self.assertGreater(r["edit"],0)
                            self.assertGreater(r["prediction"],0)
            self.assertGreater(elapsed(clock,"natural",PRIMARY)["solve"],0)
