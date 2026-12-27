from unittest import TestCase
import json
from .run import HERE,lock
from .limit import AMOUNTS,GRID,MODES
from .replay import PRICE,HORIZON,FAULTS


class Test(TestCase):
    def test_ledger(self):
        record = json.loads((HERE/"results.json").read_bytes())
        self.assertEqual(record["source"],lock())
        self.assertEqual(record["choice"],json.loads((HERE/"selection.json").read_bytes())["choice"])
        for b in record["choice"]["bills"].values():
            for fault,row in b["fees"].items():
                self.assertEqual(row["epochs"],b["calls"]["turns"]//8)
                self.assertLessEqual(row["epochs"],HORIZON)
                self.assertEqual(row["wire"],row["epochs"]*(644 if fault=="ok" else 602))
                self.assertEqual(sum(row["load"]),2*row["wire"])
        old = json.loads((HERE.parent/"direct_cancel_cuts/results.json").read_bytes())
        for tag,row in record["evaluation"]["panels"].items():
            n = 16 if tag.endswith("unseen") else 8
            self.assertEqual(set(row["faults"]),set(FAULTS))
            d = old["evaluation"]["panels"][tag]
            for f,arms in row["faults"].items():
                full = d["timely"] if f=="ok" else d["tree"]["gains"][int(f[-1])-1]
                self.assertEqual(arms["all"][0],full)
                self.assertEqual(arms["local"][:4],[0,0,0,0])
                for i,name in enumerate(MODES):
                    v = arms[name]
                    self.assertEqual(sum(v[6:9]),n)
                    self.assertEqual(sum(v[9:12]),n)
                    self.assertEqual(len(v[17:]),n)
                    self.assertLessEqual(abs(sum(v[17:])-v[0]),n)
                    self.assertLessEqual(abs(v[0]-v[3]-round(10**12*PRICE*v[2])),1)
                    self.assertLessEqual(v[13]+v[14],v[12])
                    self.assertLessEqual(v[15],v[12]*GRID)
                    self.assertLessEqual(v[4],v[5])
                    if i>=3:
                        cap = AMOUNTS[(i-3)%len(AMOUNTS)]
                        self.assertLessEqual(v[1],round(10**12*cap))
                        if cap==0:
                            self.assertEqual(v[0],0)
                            self.assertEqual(v[12],v[14])