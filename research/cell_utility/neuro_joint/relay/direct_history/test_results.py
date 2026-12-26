from hashlib import sha256
import json
from unittest import TestCase

from ..direct_socket.wire import TERMINAL
from ..direct_stream.protocol import SCHEDULE
from ..transport.frames import HEADER
from .lock import HERE
from .report import costs,elapsed,quality
from .system import COLUMNS,FIELDS,MODES,PRIMARY
from .wire import size


def load(name):
    return json.loads((HERE/name).read_text())


class Records(TestCase):
    def test_budgets(self):
        data = load("results.json")
        original = load("../direct_stream/frozen.json")["panels"]
        old = load("../direct_personal/results.json")["panels"]
        self.assertEqual(data["source"],load("source.json"))
        self.assertEqual(data["fields"],list(FIELDS))
        for k,h in data["source"]["code"].items():
            self.assertEqual(h,sha256((HERE/k).read_bytes()).hexdigest())
        self.assertEqual(set(original),set(data["panels"]))
        for key,panel in data["panels"].items():
            for subset in ("all","later"):
                self.assertEqual(panel["controls"][subset],old[key][subset])
            self.assertEqual(len(panel["variants"]),60)
            for name,case in panel["variants"].items():
                cols,policy,fmt = name.split("_")
                d = 1+len(COLUMNS[cols])
                bits,limit = MODES[fmt]
                ledger = case["ledger"]
                self.assertEqual(ledger,panel["variants"][cols+"_all_"+fmt]["ledger"])
                balance = prior = 0
                for j,r in enumerate(ledger):
                    credit,requested,charged,actual,virtual,pending,take = r
                    self.assertEqual(credit,original[key]["waves"][j]["bill"]["credit"])
                    self.assertEqual(charged,requested if take else SCHEDULE)
                    self.assertEqual(actual,balance+credit-charged)
                    self.assertEqual(bool(take),pending==0)
                    if limit!=64:
                        self.assertGreaterEqual(actual,virtual)
                        self.assertGreaterEqual(virtual,0)
                        diff = 7*(size(d,limit)-size(d,bits))
                        self.assertEqual(prior+credit>=requested+diff,bool(take))
                        self.assertEqual(virtual,prior+credit-charged-diff*take)
                    else:
                        self.assertEqual(take,1)
                    balance,prior = actual,virtual
                accepted = sum(r[-1] for r in ledger)
                cost = case["cost"]
                self.assertEqual(cost.get("updates",0),accepted)
                self.assertEqual(cost.get("ack",0),TERMINAL*accepted)
                self.assertEqual(cost.get("down",0),7*(HEADER.size+size(d,bits))*accepted)
                self.assertLessEqual(cost.get("upload",0),cost.get("plain",0))
                self.assertEqual(sum(r[2] for r in ledger),
                                 sum(cost.get(k,0) for k in ("schedule","upload","down","ack")))
                self.assertLessEqual(case["audit"]["equation"],1.e-9)
                if bits==64:
                    self.assertEqual(case["audit"]["quantization"],0)
                for subset in ("all","later"):
                    for values in case[subset].values():
                        for v in values.values():
                            self.assertTrue(0<=v<=1)
        total = costs(data["panels"].values(),PRIMARY)
        self.assertEqual(total["cost"]["credit"],356730)
        self.assertEqual(len(quality(data["panels"].values())),60)

    def test_timing(self):
        panels = load("results.json")["panels"]
        for path in ("timing.json","timing_repeat.json"):
            clock = load(path)
            self.assertEqual(set(clock["panels"]),set(panels))
            for k,rows in clock["panels"].items():
                self.assertEqual(set(rows),set(panels[k]["variants"]))
                for v in rows.values():
                    self.assertLess(v["last_edit"],v["edit"])
                    self.assertGreaterEqual(v["total"],sum(t for name,t in v.items()
                                                           if name not in ("last_edit","total")))
            self.assertGreater(elapsed(clock)["total"],0)
