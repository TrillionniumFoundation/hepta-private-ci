from unittest import TestCase
import json
from .run import HERE,lock,CUBE,digest
from .match import check_cover
from ..direct_flight_cooperate.game import summarize
from .report import compare


class Recorded(TestCase):
    def test_all(self):
        data = json.loads((HERE/"results.json").read_bytes())
        cube = json.loads((CUBE/"results.json").read_bytes())
        self.assertEqual(data["source"],lock())
        self.assertEqual(data["cube"],digest(cube))
        for role in ("original","exchanged"):
            self.assertEqual(data[role]["physical"],cube[role]["physical"])
            before = cube[role]["observed"]["panels"]
            panels = data[role]["observed"]["panels"]
            self.assertEqual(len(panels),17)
            for panel,old in zip(panels,before,strict=True):
                self.assertEqual(panel["events"],old["events"])
                prior = old["methods"]["gate"]["records"]
                lower = None
                for key in ("local","matched"):
                    case = panel["methods"][key]
                    r = case["records"]
                    self.assertEqual(check_cover(r,prior,lower),case["synergy"])
                    a = summarize(r,False)
                    self.assertEqual(digest(a),case["analysis"])
                    self.assertEqual(a["games"]["hits"]["drops"],0)
                    self.assertEqual(a["guard"][2],a["guard"][3])
                    for m,(events,wire,writes,sent,lost) in enumerate(r):
                        self.assertLess(events,1<<len(panel["events"]))
                        self.assertLessEqual(lost,sent)
                        if key=="local":
                            self.assertEqual(sent,0)
                        if m==255:
                            self.assertEqual(lost,0)
                    lower = r
            for key in ("local","matched"):
                total,full = compare(panels[1:],before[1:],key)
                self.assertGreaterEqual(total[1],full[1])
