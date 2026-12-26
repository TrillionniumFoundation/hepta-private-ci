from unittest import TestCase
import json
from ..direct_flight.simulator import digest
from .run import HERE,lock,MESH
from .report import rows,paired


class Recorded(TestCase):
    def test_receipts(self):
        data = json.loads((HERE/"results.json").read_bytes())
        reference = json.loads((MESH/"results.json").read_bytes())
        self.assertEqual(data["source"],lock())
        self.assertEqual(data["mesh"],digest(reference))
        for role in ("original","exchanged"):
            old = reference[role]["observed"]["panels"]
            live = data[role]["observed"]
            self.assertEqual(len(live),17)
            self.assertEqual(data[role]["physical"],reference[role]["physical"])
            for a,b in zip(old,live,strict=True):
                self.assertEqual(a.keys(),b.keys())
                for k,out in b.items():
                    self.assertEqual(out["history"],digest(a[k]))
                    events = [e for e,_ in a[k]["sales"]]
                    self.assertEqual(out["positions"]["early"],[[e,0] for e in events])
                    self.assertEqual(out["positions"]["deferred"],[[e,4-e//8%4] for e in events])

    def test_timings(self):
        data = json.loads((HERE/"results.json").read_bytes())
        for j,f in enumerate(("time.json","time_repeat.json")):
            clocks = json.loads((HERE/f).read_bytes())
            self.assertEqual(clocks["reverse"],j)
            for role in ("original","exchanged"):
                section = clocks[role]
                self.assertEqual(len(section["rows"]),6)
                for key,cases in section["rows"].items():
                    self.assertEqual(len(cases),17)
                    name,mode = key.rsplit("_",1)
                    for i,r in enumerate(cases):
                        self.assertEqual(sum(r[:5]),r[5])
                        self.assertEqual(sum(r[6:8]),r[8])
                        waits = section["waits"][key][i]
                        self.assertEqual([w[:2] for w in waits],
                                         data[role]["observed"][i][name]["positions"][mode])
                        self.assertTrue(all(a>0 and b>=0 for e,n,a,b in waits))
                    self.assertEqual(paired(section,name)["n"],rows(section,key)["calls"])
