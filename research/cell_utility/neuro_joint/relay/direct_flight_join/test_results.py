from unittest import TestCase
from .report import read,STEPS,PROFILES
from .run import digest,lock


class Receipts(TestCase):
    def test_cost(self):
        r = read()
        old = read("../direct_flight_ipc/results")
        self.assertEqual(r["source"],lock())
        self.assertEqual(r["previous"],digest(old))
        for name in ("original","exchanged"):
            panels = r[name]["observed"]["panels"]
            self.assertEqual(len(panels),17)
            for p,b in zip(panels,old[name]["observed"]["panels"],strict=True):
                self.assertEqual(set(p),set(PROFILES))
                for k,row in p.items():
                    previous = b[k]
                    self.assertEqual(previous["writes"]-row["writes"],0 if k=="support" else 21)
                    for field in ("wire","sales","net"):
                        self.assertEqual(row[field],previous[field])
                    self.assertEqual(row["adjusted"],[row["net"]-h*(row["writes"]-2079) for h in (0,8,32)])

    def test_times(self):
        for order in ("time","time_repeat"):
            x = read(order)
            for name in ("original","exchanged"):
                entries = x[name]["ipc"]
                self.assertEqual(len(entries),11)
                for key,group in entries.items():
                    self.assertEqual(len(group),17)
                    for row in group:
                        if key=="support":
                            continue
                        self.assertEqual(len(row["delays"]),7)
                        for values in row["delays"]:
                            self.assertEqual(len(values),len(STEPS))
                            reply,request,send,terminal,report,ack,closed = values
                            self.assertTrue(0 <= reply <= request <= send <= report <= ack <= closed)
                            if key.endswith("_joined"):
                                self.assertTrue(send <= terminal <= report)
                            else:
                                self.assertTrue(reply <= terminal <= request)
