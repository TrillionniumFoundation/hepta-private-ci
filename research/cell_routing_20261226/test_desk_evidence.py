"""Audit all physical receipts, and force independent detection of a damaged assignment."""
from pathlib import Path
import json
import unittest

from desk_evidence import verify
from desk_panel import PANELS,TEACHERS,digest,episodes
from desk_trace import sources,trace

BASE = Path(__file__).resolve().parent


def read(n):
    return json.loads((BASE/(n+".json")).read_bytes())


class Witness(unittest.TestCase):
    def test_live(self):
        tables,_ = sources(BASE)
        for k in TEACHERS:
            info = read("desk_teachers")["live"][k]
            raw = read("desk_"+k)
            checks = []
            calls = []
            for p in PANELS:
                for i,path in enumerate(episodes(p)):
                    if not i%48:
                        receipt = trace(tables[k],path)
                        checks.append([p,i,receipt])
                        calls.extend([j,raw["values"][j]] for j in receipt[0])
            self.assertEqual((len(checks),len(calls)),(info["attempts"],info["forward"]))
            self.assertEqual((digest(checks),digest(calls)),(info["transcript"],info["scores"]))
            self.assertEqual(info["token_hash"],raw["profile"]["token_hash"])

    def test_complete_cover(self):
        rec = read("desk_witness")
        result = verify(BASE,rec)
        self.assertEqual(result,read("desk_verified"))
        self.assertEqual(sum(v["totals"][0] for v in rec["results"].values()),10584)
        self.assertEqual(sum(v["totals"][2] for v in rec["results"].values()),193536)
        rec["results"]["length"]["sizes"][5]+=1
        with self.assertRaises(ValueError):
            verify(BASE,rec)


if __name__=="__main__":
    unittest.main()
