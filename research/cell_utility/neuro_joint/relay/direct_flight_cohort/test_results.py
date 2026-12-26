from unittest import TestCase
from .report import read
from .run import digest,lock
from .verify import ARMS


class Results(TestCase):
    def test_service(self):
        result = read()
        old = read("../direct_flight_meter/results")
        previous = read("../direct_flight_ipc/results")
        self.assertEqual(result["source"],lock())
        self.assertEqual(result["meter"],digest(old))
        self.assertEqual(result["previous"],digest(previous))
        for name in ("original","exchanged"):
            observed = result[name]["observed"]["panels"]
            self.assertEqual(len(observed),17)
            for p,prior,ipc in zip(observed,old[name]["observed"]["panels"],previous[name]["observed"]["panels"],
                                   strict=True):
                for k,w,_ in ARMS:
                    key = f"{k}_{w}"
                    r,v = p[key],prior["profiles"][key]
                    self.assertEqual(r["sales"],v["trace"][0])
                    self.assertEqual(r["net"],v["net"])
                    self.assertEqual(r["balance"],v["counts"][10])
                    self.assertEqual(r["background"],v["background"])
                    self.assertLessEqual(r["background"],511)
                    self.assertEqual(r["wire"],ipc["support"]["wire"]+r["background"]+r["controls"])
                    self.assertEqual(r["adjusted"],[r["net"]-h*(r["writes"]-2079) for h in (0,8,32)])
                    self.assertEqual(r["prior_net"],[r["net"]-h*(r["writes"]-2079+21) for h in (0,8,32)])

    def test_native(self):
        for t in (read("time"),read("time_repeat")):
            for name in ("original","exchanged"):
                ipc = t[name]["ipc"]
                for key,values in ipc.items():
                    if key == "native":
                        self.assertTrue(all(len(seq)==136 for seq in values.values()))
                    else:
                        self.assertEqual(len(values),17)
