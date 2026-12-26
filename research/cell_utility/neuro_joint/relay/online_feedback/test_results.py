import json
from unittest import TestCase

from .lock import HERE
from .scoring import MODES,gates
from .session import START,TOKEN


class OnlineReport(TestCase):
    def test_bytes(self):
        result = json.loads((HERE/"results.json").read_text())
        self.assertEqual(result["gates"],gates(result["seeds"],result["scores"]))
        for s,group in result["seeds"].items():
            self.assertEqual(result["setup"][s],7416)
            for name in MODES:
                record = group[name]
                for phase,n,m,k in (("complete",83762,168,8),("clean",73120,147,7)):
                    cost = record[phase]
                    self.assertEqual((cost["rows"],cost["batches"]),(n,m))
                    self.assertEqual(cost["framing"],m*18*20)
                    self.assertEqual(cost["tokens"],m*2*TOKEN)
                    self.assertEqual(cost["projection"],n*35)
                    self.assertEqual(cost["snapshot"],k*241*8)
                    self.assertEqual(cost["probability"],n*8)
                    self.assertEqual(cost["diagnostic"],n*8)
                    self.assertEqual(cost["setup"],16*20+START.size)
                    self.assertEqual(cost["total"],sum(v for k,v in cost.items()
                                     if k not in ("total","rows","batches")))
                expected = 1969 if name=="mixed" else record["clean"]["total"]
                self.assertEqual(record["withdraw_bytes"],expected)
                self.assertEqual(record["complete"],group["mixed"]["complete"])

    def test_paired(self):
        result = json.loads((HERE/"results.json").read_text())
        q = result["scores"]
        self.assertEqual(sum(x["dialogues"] for x in q["sources"]),8204)
        self.assertEqual(q["post"]["dialogues"]+q["sources"][0]["dialogues"],8204)
        for method in ("baseline",*MODES):
            numerator = sum(x["dialogues"]*x[method] for x in q["sources"][1:])
            self.assertAlmostEqual(q["post"][method],numerator/q["post"]["dialogues"])
        for method in ("baseline","matched"):
            self.assertAlmostEqual(q["post"]["mixed"]-q["post"][method],q["paired"][method][0])
        for method in MODES:
            self.assertEqual(sum(q["counts"][method].values()),8)
