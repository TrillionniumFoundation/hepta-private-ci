from unittest import TestCase
import json
from .run import HERE,lock,MESH,REMOVED
from ..direct_flight.simulator import digest
from .game import summarize,score,ORDERS,METRICS
from .report import stats


class Recorded(TestCase):
    def test_all(self):
        data = json.loads((HERE/"results.json").read_bytes())
        mesh = json.loads((MESH/"results.json").read_bytes())
        removed = json.loads((REMOVED/"results.json").read_bytes())
        self.assertEqual(data["source"],lock())
        self.assertEqual(data["mesh"],digest(mesh))
        self.assertEqual(data["removed"],digest(removed))
        for role in ("original","exchanged"):
            self.assertEqual(data[role]["physical"],mesh[role]["physical"])
            panels = data[role]["observed"]["panels"]
            self.assertEqual(len(panels),17)
            for i,panel in enumerate(panels):
                for key,v in panel["methods"].items():
                    rows = v["records"]
                    self.assertEqual(len(rows),256)
                    self.assertEqual(digest(summarize(rows,key=="gate")),v["analysis"])
                    prior = mesh[role]["observed"]["panels"][i][key]
                    self.assertEqual([e for j,e in enumerate(panel["events"]) if rows[-1][0]>>j&1],
                                     [e for e,m in prior["sales"]])
                    self.assertEqual(list(score(rows[-1])),[prior["counts"][u] for u in (0,11,12,13)])
                    for j,r in enumerate(removed[role]["observed"]["panels"][i][key]["silent"]):
                        self.assertEqual(list(score(rows[255^(1<<j)])),[r[u] for u in (6,19,20,21)])
                    for mask,(e,wire,writes,n,lost) in enumerate(rows):
                        self.assertLess(e,1<<len(panel["events"]))
                        self.assertLessEqual(lost,n)
                        self.assertGreaterEqual(wire*5,writes*18)
            for key in ("gate","learn2"):
                pooled = stats(panels[1:],key)
                self.assertEqual(sum(r[0] for r in pooled["levels"]),16*256)
                for k in METRICS:
                    v = pooled["games"][k]
                    self.assertEqual(sum(v["edge"]),16384)
                    self.assertEqual(sum(v["pair"]),28672)
                    self.assertEqual(sum(v["joint"]["marginal"]),ORDERS*v["full"])
