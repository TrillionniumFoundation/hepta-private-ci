import unittest
from .report import read
from .codec import MAX,MODES


class Test(unittest.TestCase):
    def test_isolation(self):
        counts,timings = read()
        for d,v in counts.items():
            for p,table in v["policies"].items():
                for name,r in table.items():
                    bill = r["cost"]
                    self.assertEqual(bill["headers"],7*bill["confirmed"])
                    self.assertEqual(bill["resets"]*6,bill["reset"]+bill["reset_echo"])
                    self.assertEqual(bill["all_bytes"],bill["previous_control"]+bill["payload"]+
                                     16*bill["confirmed"]+6*bill["resets"])
                    self.assertEqual(bill["all_bytes"],sum(x["all_bytes"] for x in r["strata"].values()))
                    self.assertLessEqual(bill["peak_tail"],MAX)
                    self.assertEqual(len(r["randomized"]),16)
                    if p!="task":
                        self.assertEqual(bill["available"],0)
                        self.assertTrue(all(entry[1]==0 for entry in r["randomized"]))
                if p!="task":
                    self.assertEqual(table["history"]["cost"]["payload"],table["zlib"]["cost"]["payload"])
            for mode in MODES:
                clock = timings[d][mode]
                self.assertEqual(len(clock["raw_ns"]),5)
                for k in ("cpu","wall"):
                    self.assertEqual(sorted(row[k] for row in clock["raw_ns"])[2],clock["median_ns"][k])

    def test_failure(self):
        counts,_ = read()
        for v in counts.values():
            r = v["policies"]["task"]["history"]
            bill = r["cost"]
            base,n = bill["all_bytes"],bill["confirmed"]
            faults = r["faults"]
            self.assertEqual(faults["ack"]["isolated_total"],base+bill["payload"]+10*n)
            self.assertEqual(faults["receipt"]["isolated_total"],base+6*n)
            self.assertEqual(faults["missing"]["recovery_reset"],6*bill["available"])
            self.assertEqual(faults["twice"]["confirmed"],0)
            self.assertEqual(faults["unconfirmed"]["confirmed"],0)
            self.assertEqual(faults["ack"]["confirmed"],n)
