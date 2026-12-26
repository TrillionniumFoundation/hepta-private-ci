from unittest import TestCase
import json
from ..direct_flight.simulator import digest
from .run import HERE,lock,MESH
from .report import measured,stats


class Recorded(TestCase):
    def test_lock(self):
        result = json.loads((HERE/"results.json").read_bytes())
        baseline = json.loads((MESH/"results.json").read_bytes())
        self.assertEqual(result["source"],lock())
        self.assertEqual(result["mesh"],digest(baseline))
        for role in ("original","exchanged"):
            self.assertEqual(result[role]["physical"],baseline[role]["physical"])
            recorded = result[role]["observed"]
            self.assertEqual(len(recorded["panels"]),17)
            for panel in recorded["panels"]:
                for k in ("learn2","rolling2"):
                    group = panel[k]
                    for profile in ("full","dirty","sparse"):
                        r = group[profile]
                        self.assertGreaterEqual(r[0],r[1])
                        self.assertGreaterEqual(r[2],r[3])
                        self.assertEqual(r[2:4],group["full"][2:4])
                    self.assertEqual(group["dirty"][:6],group["sparse"][:6])
            for k in ("learn2","rolling2"):
                self.assertEqual(stats(recorded,k,"full")["available"],
                                 stats(recorded,k,"sparse")["available"])

    def test_clock(self):
        for i,f in enumerate(("time.json","time_repeat.json")):
            data = json.loads((HERE/f).read_bytes())
            self.assertEqual(data["reverse"],i)
            for k in ("original","exchanged"):
                self.assertEqual(len(data[k]["timings"]),7)
                for method,rows in data[k]["timings"].items():
                    self.assertEqual(len(rows),17)
                    for row in rows:
                        for j in (0,1):
                            self.assertEqual(row["local"][j],sum(row[s][j] for s in
                                             ("setup","prepare","install","close_date")))
                            self.assertGreaterEqual(row["through_last"][j],row["local"][j]+row["route"][j])
                    self.assertGreater(measured(data[k],method)["local"][1],0)
