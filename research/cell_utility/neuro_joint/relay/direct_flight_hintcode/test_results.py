from unittest import TestCase
from .report import read
from .run import digest,lock
from .attach import verify


class Replay(TestCase):
    def test_all(self):
        data = read()
        self.assertEqual(data["source"],lock())
        for key in ("half","hint"):
            prior = read("../direct_flight_"+key+"/results")
            self.assertEqual(data[key],digest(prior))
            for name in ("original","exchanged"):
                old = prior[name]["observed"]
                for method in (["one"] if key=="half" else old["rules"][1:]):
                    for r,p in zip(data[name][method],old["panels"],strict=True):
                        verify(r,p["methods"][method],old["fields"])
                        for row in r.values():
                            self.assertGreaterEqual(row[2],6*row[4]+9*(row[3]-row[4]))
                        if method=="one":
                            self.assertEqual(r["down"],[0]*5)
                            self.assertEqual(r["up"][0],11*r["up"][3])
