from unittest import TestCase
import json
from .run import HERE,PREVIOUS,lock,economics,digest,MODES
from .report import sums


class Recorded(TestCase):
    def test_sessions(self):
        d = json.loads((HERE/"results.json").read_bytes())
        self.assertEqual(d["source"],lock())
        self.assertEqual(set(d["sessions"]),set(MODES))
        self.assertEqual(len({r["receipt"] for r in d["sessions"].values()}),1)
        for k,row in d["sessions"].items():
            self.assertEqual((row["sessions"],row["full"]),(256,4))
            self.assertEqual(row["bytes"],2744+336*k.startswith("dense")+14*k.endswith("_status"))
            self.assertEqual(row["writes"],56+14*k.endswith("_status"))

    def test_prices(self):
        d = json.loads((HERE/"results.json").read_bytes())
        prior = json.loads((PREVIOUS/"results.json").read_bytes())
        self.assertEqual(d["previous"],digest(prior))
        for role in ("original","exchanged"):
            self.assertEqual(d[role],economics(prior[role]["observed"]["panels"]))
            for cases in d[role].values():
                self.assertEqual(len(cases),17)
                for row in sums(cases[1:]):
                    for j,f in enumerate((0,8,32)):
                        self.assertEqual(row[5+3*j]-row[4+3*j],16*14*(1+f))
