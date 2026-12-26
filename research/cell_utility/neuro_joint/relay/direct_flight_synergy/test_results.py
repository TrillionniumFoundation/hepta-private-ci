from unittest import TestCase
from .report import read
from .run import lock,digest
from .solicit import PLANS,label,provision


class Receipt(TestCase):
    def test_game(self):
        witness = read("../direct_flight_witness/selection")
        result = read()
        self.assertEqual(result["source"],lock())
        self.assertEqual(result["previous"],digest(witness))
        for name in ("original","exchanged"):
            p = result[name]["observed"]["panels"]
            older = witness[name]["observed"]["panels"]
            self.assertEqual(len(p),17)
            for row,old in zip(p,older,strict=True):
                self.assertEqual(row["old"],[old["views"][k][0] for k in ("local","gate","complete","full")])
                self.assertEqual(len(row["positive"]),row["old"][3])
                self.assertEqual(sum(v["gate"] for v in row["positive"]),row["old"][1])
                self.assertEqual(sum(bool(v["complete"]) or v["kind"]=="local"
                                     for v in row["positive"]),row["old"][2])
                for v in row["positive"]:
                    self.assertEqual(sum(v["shares"]),5040*(v["kind"]!="local"))
                    self.assertEqual(v["shares"][v["buyer"]],0)
                    supports = v["supports"]
                    self.assertTrue(0 <= max(n.bit_count() for n in supports) <= 2)
                    self.assertTrue(all(a&b != a for a in supports for b in supports if a!=b))
                    winners = [s for s in range(256) if not s >> v["buyer"] & 1 and
                               any(s & m == m for m in supports)]
                    self.assertEqual(len(winners),v["winning"])

    def test_costs(self):
        for name in ("original","exchanged"):
            d = read()[name]["observed"]
            for row in d["panels"]:
                maximum = row["old"][3]-row["old"][0]
                ideal = dict(zip(d["fields"],row["oracle"]["counts"],strict=True))
                self.assertEqual(ideal["hit"],maximum)
                self.assertEqual(ideal["queries"],maximum+ideal["two"])
                for plan in PLANS:
                    direction,length,gate,stop = plan
                    service = row["methods"][label(plan)]
                    b = dict(zip(d["fields"],service["counts"],strict=True))
                    h,t = b["hit"],b["two"]
                    self.assertEqual(sum(service["rewards"]),8000*h)
                    self.assertEqual(h,b["solo"]+t)
                    self.assertEqual(b["setup"],172*len(provision(plan)))
                    self.assertEqual(b["messages"],3*b["queries"]+5*(h+t))
                    self.assertEqual(b["empty"]+b["nonempty"],b["queries"])
                    self.assertLessEqual(b["repeated"],b["sent"])
                    self.assertLessEqual(b["sent"],b["unique"])
                    self.assertLessEqual(b["unique"],b["raw"])
                    self.assertLessEqual(h,maximum)
                    if length==7 and not gate:
                        self.assertEqual(h,maximum)
                        self.assertLessEqual(b["net_active"],ideal["net_active"])
                    self.assertEqual(b["requests_wire"],14*b["queries"]+10*b["sent"])
                    self.assertEqual(b["authorization_wire"],18*(h+t))
                    self.assertEqual(b["net_new"],1000*h-b["setup"]-
                                     b["requests_wire"]-b["authorization_wire"])
                    for fee in (8,32):
                        self.assertEqual(b["overhead_"+str(fee)],b["net_new"]-
                                         fee*(b["messages"]+b["setup_messages"]))
                    self.assertEqual(b["queries"],b["rounds"]*(1 if stop else length))
                    if stop:
                        base = row["methods"][label((direction,length,gate,False))]["counts"]
                        self.assertEqual(h,base[0])
                        self.assertLessEqual(b["queries"],base[3])
