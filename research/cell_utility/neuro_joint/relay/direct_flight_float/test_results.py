import unittest
from .run import lock,digest
from .report import read
from .ledger import CAPS, RATES, TIMES, STAGES
from .study import summarize


class PublishedCash(unittest.TestCase):
    def test_bounds(self):
        result, old = read("results"), read("../direct_flight_grant/results")
        self.assertEqual(result["source"], lock())
        self.assertEqual(result["grants"], digest(old))
        for name in ("original","exchanged"):
            data = result[name]
            self.assertEqual(data["physical"], old[name]["physical"])
            panels = data["observed"]["panels"]
            self.assertEqual(len(panels),17)
            self.assertEqual(data["original"], summarize(panels[:1]))
            self.assertEqual(data["reordered"], summarize(panels[1:]))
            for p, prior in zip(panels,old[name]["observed"]["panels"], strict=True):
                self.assertEqual(p["fees"], prior["fees"])
                self.assertEqual(p["scans"], prior["scans"])
                self.assertEqual(p["waits"], prior["waits"])
                self.assertEqual(len(p["scenarios"]), 4+prior["paid"])
                for mode, s in p["scenarios"].items():
                    m,g,h,w = s["counts"]
                    self.assertEqual(m, prior["paid"])
                    self.assertEqual(w, prior["wire"])
                    if mode == "paid":
                        self.assertEqual(m, g)
                        self.assertEqual(h, sum(prior["policies"]["first"]["route"]["wire"]))
                    elif mode.startswith("failure_"):
                        self.assertEqual(g, m-1)
                    else:
                        self.assertEqual(g, 0)
                    self.assertEqual(len(s["readings"]), 2*len(TIMES)*len(RATES))
                    for j, fee in enumerate(("absolute", "context")):
                        for k, rate in enumerate(RATES):
                            offset = (len(RATES)*j+k)*len(TIMES)
                            net = g*(10000-rate)-1000*m-h-w-p["fees"][fee]
                            last = 0
                            for t, key in enumerate(TIMES):
                                a,b,c,d,e,f,q,*flags = s["readings"][offset+t]
                                self.assertEqual(len(flags),len(CAPS))
                                self.assertTrue(a >= b and c >= d and c >= a and c >= last)
                                last = c
                                self.assertEqual(d,max(0,-net))
                                self.assertEqual(e,net)
                                self.assertTrue(0 < f == q < len(STAGES))
                                self.assertEqual([bool(y) for y in flags], [n < c for n in CAPS])
                                if key == "after_audit" or not g:
                                    self.assertEqual(c,g*rate+1000*m+h+w+p["fees"][fee])
