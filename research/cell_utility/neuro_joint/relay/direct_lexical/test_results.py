from hashlib import sha256
import json
from unittest import TestCase

from ..direct_history.system import COLUMNS
from ..direct_history.wire import size
from ..direct_socket.wire import TERMINAL
from ..direct_stream.protocol import SCHEDULE
from ..transport.frames import HEADER
from .lock import HERE
from .report import costs,elapsed,quality
from .run import FIELDS,FORMATS,MODES,PRIMARY
from .wire import width


def load(name):
    return json.loads((HERE/name).read_text())


class Results(TestCase):
    def test_traffic(self):
        data = load("results.json")
        prior = load("../direct_history/results.json")["panels"]
        self.assertEqual(data["source"],load("source.json"))
        self.assertEqual(data["fields"],list(FIELDS))
        for k,h in data["source"]["code"].items():
            self.assertEqual(h,sha256((HERE/k).read_bytes()).hexdigest())
        self.assertEqual(set(data["panels"]),set(prior))
        for key,panel in data["panels"].items():
            cases = panel["variants"]
            self.assertEqual(len(cases),30)
            for subset in ("all","later"):
                self.assertEqual(panel["controls"][subset],prior[key]["controls"][subset])
            for name,case in cases.items():
                cols,fmt,mode = name.split("_")
                d = len(COLUMNS[cols])+1
                bits,limit = FORMATS[fmt]
                self.assertIn(mode,MODES)
                base = cases[cols+"_"+fmt+"_isotropic"]
                self.assertEqual(case["ledger"],base["ledger"])
                self.assertEqual(case["cost"],base["cost"])
                funds = virtual = 0
                for j,r in enumerate(case["ledger"]):
                    credit,request,charged,rest,left,take,pending = r
                    self.assertEqual(credit,prior[key]["variants"][cols+"_all_b8"]["ledger"][j][0])
                    self.assertEqual(charged,request if take else SCHEDULE)
                    diff = 14*(width(limit)-width(bits))
                    self.assertEqual(bool(take),virtual+credit>=request+diff)
                    self.assertEqual(bool(take),pending==0)
                    self.assertEqual(rest,funds+credit-charged)
                    self.assertEqual(left,virtual+credit-charged-diff*take)
                    self.assertTrue(rest>=left>=0)
                    funds,virtual = rest,left
                cost = case["cost"]
                count = sum(r[5] for r in case["ledger"])
                self.assertEqual(count,cost.get("updates",0))
                self.assertEqual(cost.get("ack",0),TERMINAL*count)
                self.assertEqual(cost.get("down",0),7*count*(HEADER.size+size(d,8)+width(bits)))
                self.assertEqual(cost.get("upload",0),cost.get("history_up",0)+7*count*width(bits))
                self.assertEqual(cost.get("lexical_both",0),14*count*width(bits))
                self.assertEqual(sum(r[2] for r in case["ledger"]),
                                 sum(cost.get(k,0) for k in ("schedule","upload","down","ack")))
                if count:
                    for k in ("identity","history","local"):
                        self.assertLess(case["audit"][k][1],1.e-8)
                    if mode=="zeros":
                        self.assertEqual(case["audit"]["incoming"],[0.,0.])
                if mode=="zeros" and count==4:
                    for subset in ("all","later"):
                        self.assertEqual(case[subset],panel["controls"][cols][subset])
        panels = data["panels"].values()
        self.assertEqual(costs(panels,PRIMARY)["cost"]["credit"],356730)
        self.assertEqual(len(quality(panels)),30)

    def test_time(self):
        data = load("results.json")
        for name in ("timing.json","timing_repeat.json"):
            clock = load(name)
            self.assertEqual(set(clock["panels"]),set(data["panels"]))
            for k,panels in clock["panels"].items():
                self.assertEqual(set(panels),set(data["panels"][k]["variants"]))
                for v in panels.values():
                    self.assertLess(v["last_edit"],v["edit"])
                    self.assertGreaterEqual(v["total"],sum(t for n,t in v.items()
                                                           if n not in ("total","last_edit")))
            self.assertGreater(elapsed(clock)["total"],0)
