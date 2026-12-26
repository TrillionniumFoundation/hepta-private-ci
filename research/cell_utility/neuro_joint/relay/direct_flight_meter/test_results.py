from unittest import TestCase
from .report import read
from .run import lock,digest
from .counter import START
from .study import CASES


class MeterCharges(TestCase):
    def test_costs(self):
        data = read()
        quota = read("../direct_flight_511/results")
        self.assertEqual(data["source"],lock())
        self.assertEqual(data["previous"],digest(quota))
        for name in ("original","exchanged"):
            prior = quota[name]["observed"]["panels"]
            current = data[name]["observed"]["panels"]
            self.assertEqual(len(current),17)
            for p,j in zip(current,prior,strict=True):
                for width,rule in CASES:
                    summary = p["profiles"][f"{rule}_{width}"]
                    fees = summary["wire"]
                    bought,lost,dropped,saved,moved,late = summary["trace"]
                    self.assertEqual(1000*(bought+lost),j["free"]["tool"])
                    self.assertEqual(1000*(bought+dropped-saved),j["both"]["tool"])
                    self.assertTrue(moved <= bought and late <= lost)
                    self.assertEqual(len(summary["owners"]),bought)
                    price = summary["up"]+summary["down"]
                    self.assertEqual(summary["background"],price+fees[0]+summary["fee"])
                    self.assertLessEqual(summary["background"],511)
                    self.assertEqual(summary["net"],1000*bought-price-summary["fee"]-sum(fees))
                    values = summary["counts"]
                    self.assertEqual(values[0],sum(j["free"]["senders"]))
                    self.assertEqual(values[8]+values[10],START)
                    self.assertEqual(values[8]-values[9],price)
                    self.assertLessEqual(values[8],values[7])
                    self.assertEqual(values[11]+values[4],sum(summary["senders"]))
                    self.assertEqual(values[12],sum(x>0 for x in summary["senders"]))
                    if width == 32:
                        self.assertEqual(values[1],0)
                    if rule in ("cycle","offset") and summary["stopped"] is not None:
                        self.assertLess(values[10],7*(2+width//8))
