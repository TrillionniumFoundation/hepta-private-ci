from unittest import TestCase
from .run import lock,digest
from .market import PROFILES,DENIED
from .report import read


class Charges(TestCase):
    def test_costs(self):
        data = read()
        quota = read("../direct_flight_511/results")
        earlier = read("../direct_flight_carry/results")
        self.assertEqual(data["source"],lock())
        self.assertEqual(data["previous"],digest(quota))
        self.assertEqual(data["carry"],digest(earlier))
        for name in ("original","exchanged"):
            panels = data[name]["observed"]["panels"]
            self.assertEqual(len(panels),17)
            for p,r,c in zip(panels,quota[name]["observed"]["panels"],
                             earlier[name]["observed"]["panels"],strict=True):
                support = p["support"]
                self.assertEqual(support["wire"],c["local"][8])
                self.assertEqual(support["writes"],2079)
                for key,(arm,mode,initial) in PROFILES.items():
                    x = p[key]
                    sent = x["phases"].values()
                    self.assertEqual(sum(k[0]+k[2] for k in sent),x["wire"])
                    self.assertEqual(sum(k[1]+k[3] for k in sent),x["writes"])
                    self.assertEqual(x["wire"]-support["wire"],x["background"]+x["others"])
                    self.assertEqual(x["net"],2000*x["sales"]-1000*x["tools"]-x["background"]-x["others"])
                    self.assertEqual(x["adjusted"],[x["net"]-h*(x["writes"]-2079) for h in (0,8,32)])
                    self.assertEqual(sum(x["delays"]),len(x["owners"]))
                    self.assertGreaterEqual(initial+x["net"],0)
                    if key == "support":
                        continue
                    expected = r[arm]["details"][mode]
                    self.assertEqual(x["background"],expected["background"])
                    self.assertEqual(x["prices"],[r[arm]["up"],r[arm]["down"]])
                    if key == "deny":
                        self.assertEqual(x["tools"],0)
                        self.assertTrue(all(y == DENIED for y in x["owners"]))
                    else:
                        self.assertEqual(x["owners"],r[arm]["route"]["owners"])
                        self.assertEqual(x["net"],expected["net"])

    def test_measurements(self):
        for report in (read("time"),read("time_repeat")):
            for name in ("original","exchanged"):
                for profile in PROFILES:
                    timings = report[name]["ipc"][profile]
                    self.assertEqual(len(timings),17)
                    for row in timings:
                        self.assertEqual(len(row["reports"]),7)
                        self.assertEqual(row["total_cpu"],row["complete"][1]+row["child_cpu"])
                        self.assertTrue(row["socketpairs"][0] < row["forked"][0] < row["closed"][0]
                                        < row["complete"][0])
