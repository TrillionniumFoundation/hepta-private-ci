import unittest
from .report import read
from .run import lock, digest
from .experiment import summarize
from .value import ORDERS, ALL


class PublishedOffer(unittest.TestCase):
    def test_payoff(self):
        x, carry = read("results"), read("../direct_flight_carry/results")
        self.assertEqual(x["source"], lock())
        self.assertEqual(x["baseline"], digest(carry))
        self.assertEqual(x["selection"], carry["selection"])
        for name in ("original", "exchanged"):
            r = x[name]["observed"]["panels"]
            self.assertEqual(x[name]["original"], summarize(r[:1]))
            self.assertEqual(x[name]["reordered"], summarize(r[1:]))
            self.assertEqual(len(r), 17)
            for p, prior in zip(r, carry[name]["observed"]["panels"], strict=True):
                values = p["values"]
                self.assertEqual(len(values), 256)
                self.assertEqual(values[0], [0]*6)
                self.assertEqual(values[ALL][1:3], prior["omit_gate"][2:4])
                self.assertEqual(values[ALL][-1], prior["omit_gate"][-1]-prior["local"][-1])
                self.assertEqual(sum(p["coverage"]), values[ALL][0])
                self.assertEqual(values[p["best"]][-1], max(v[-1] for v in values))
                for row in values:
                    h, u, d, s, t, net = row
                    self.assertEqual(s, 19*h)
                    self.assertEqual(t, h)
                    self.assertEqual(net, 9000*h-u-d)
                for i, (share, muted) in enumerate(zip(p["shares"], p["drop"], strict=True)):
                    self.assertEqual(share[2], share[0]*9000-share[1])
                    self.assertEqual(share[3], muted[0])
                    self.assertEqual(share[4], values[ALL][-1]-values[ALL ^ (1 << i)][-1])
                    self.assertEqual(muted[4:6], [0, 0])
                    self.assertGreaterEqual(muted[6], muted[0])
                self.assertEqual(sum(v[2] for v in p["shares"]), ORDERS*values[ALL][-1])
