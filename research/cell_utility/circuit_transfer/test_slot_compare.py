from pathlib import Path
import json
import unittest


def read(name):
    return json.loads(Path(__file__).with_name(name).read_bytes())


class Paired(unittest.TestCase):
    def test_outputs(self):
        lock = read("slot_lock.json")
        fast = read("slot_fast.json")
        rows = read("slot_compare.json")
        self.assertEqual(set(rows),{"0","1"})
        for tag,group in rows.items():
            self.assertEqual([x["idx"] for x in group],list(range(8)))
            self.assertEqual(sum(x["first"]=="original" for x in group),4)
            for i,item in enumerate(group):
                a,b = [item["models"][key] for key in ("original","pivot")]
                slow = lock["table"][tag]["methods"]["cone"]["rows"][i]
                self.assertEqual(a["hash"],slow["matrix"])
                self.assertEqual(b["hash"],fast[tag][i]["matrix"])
                self.assertEqual(item["different"]==0,a["hash"]==b["hash"])
                self.assertEqual(a["train"],slow["details"]["train_after"])
                self.assertEqual(b["primal"],fast[tag][i]["primal"])
                self.assertEqual(item["actions"],[0]*4)
                self.assertEqual(item["top"],dict(train=0,old=0,selection=0))
                for x in (a,b):
                    self.assertGreater(min(x["cpu_ns"],x["wall_ns"]),0)
                self.assertLess(item["maximum"],3.e-8)
                self.assertLess(abs(a["primal"]-b["primal"]),1.e-12)
