from unittest import TestCase
from .run import lock, digest
from .register import ARMS, CAPPED, CAPS, HOLD
from .report import read, totals


class ExactCost(TestCase):
    def test_result(self):
        result = read()
        self.assertEqual(result["source"],lock())
        self.assertEqual(result["admission"],digest(read("../direct_flight_admit/results")))
        for name in ("original","exchanged"):
            xs = result[name]["observed"]["panels"]
            self.assertEqual(len(xs),17)
            for panel in xs:
                for arm in ARMS:
                    p = panel[arm]
                    loc, new, lost, omitted, dropped, own, retained = totals(p["notices"])
                    self.assertEqual((loc,new),(omitted+own, lost+dropped+retained))
                    self.assertEqual(retained,p["hits"][8])
                    self.assertEqual(retained,sum(p["route"]["wins"]))
                    self.assertTrue(all(a & b == a for a,b in zip(p["public"],p["backups"],strict=True)))
                    self.assertLessEqual(p["peak"],42*sum(p["senders"]))
                    self.assertLessEqual(p["up"]+p["down"],p["peak"])
                    self.assertEqual((p["tool"],p["reward"]),(1000*retained,8000*retained))
                    for k, details in p["details"].items():
                        wire = p["up"]+p["down"]+p["fees"][k]
                        self.assertEqual(details["background"],wire+p["route"]["wire"][0])
                        self.assertEqual(details["net"],1000*retained-wire-sum(p["route"]["wire"]))
                        if arm in CAPPED:
                            self.assertLessEqual(details["background"],HOLD)
                            self.assertTrue(max(p["senders"]) <= 1 and own+retained <= 8)
                            for rows in details["funding"].values():
                                for b,row in zip(CAPS,rows,strict=True):
                                    self.assertEqual(row[0],int(b>=HOLD))
                                    self.assertEqual(retained,row[5]+row[7]+row[8])
                                    self.assertGreaterEqual(row[16]+b,0)
                                    self.assertEqual(row[16],10000*row[9]-sum(row[10:16]))
                                    if row[0]:
                                        self.assertEqual(row[17],HOLD-details["background"])
                                        self.assertEqual(row[12],p["route"]["wire"][0])
