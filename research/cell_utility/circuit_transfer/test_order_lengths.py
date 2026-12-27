from hashlib import sha256
from pathlib import Path
import json
import os
import unittest

import order_lengths as l


class Histograms(unittest.TestCase):
    def test_counts(self):
        raw = (l.c.HERE/"order_censor.json").read_bytes()
        self.assertEqual(sha256(raw).hexdigest(),l.PIN)
        q = json.loads(raw)["orders"]
        records = json.loads((l.c.HERE/"order_lengths.json").read_bytes())
        self.assertEqual(sorted(records),sorted(q))
        for n,z in records.items():
            self.assertEqual(sorted(z),sorted(l.c.RULES))
            for policy,rows in z.items():
                self.assertEqual([r[0] for r in rows],sorted(set(r[0] for r in rows)))
                self.assertTrue(all(n>0 and a>=0 and b>=0 and a+b>0 for n,a,b in rows))
                hit = sum(r[2] for r in rows)
                error = sum(r[1] for r in rows)
                paid = sum(r[0]*r[2] for r in rows)
                self.assertEqual([hit+error,hit,error,paid,paid-2*error],q[n]["stop"][policy]["all"][2:7])

    @unittest.skipUnless(os.getenv("ORDER_ARCHIVE") and os.getenv("ORDER_TELE"),"raw simulation data")
    def test_original(self):
        rows = l.report(Path(os.environ["ORDER_ARCHIVE"]),Path(os.environ["ORDER_TELE"]))
        self.assertEqual(rows,json.loads((l.c.HERE/"order_lengths.json").read_bytes()))


if __name__=="__main__":
    unittest.main()
