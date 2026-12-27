import json
import os
from hashlib import sha256
from pathlib import Path
from statistics import median
import unittest
import order_guard as g

HERE = Path(__file__).resolve().parent
N = json.loads((HERE/"order_guard_native.json").read_bytes())
C = json.loads((HERE/"order_guard_clock.json").read_bytes())
ROOT = os.getenv("HIA_ROOT")
COMPILER = os.getenv("HIA_COMPILER")


class Frames(unittest.TestCase):
    def test_measurement(self):
        self.assertEqual(sha256((HERE/"order_guard.hia").read_bytes()).hexdigest(),N["build"]["source"])
        self.assertEqual(sum(N["widths"].values()),N["batches"])
        self.assertEqual(sum(int(k)*v for k,v in N["widths"].items()),N["decisions"])
        self.assertEqual(N["batches"]+9*N["decisions"],N["buffer_bytes"])
        self.assertEqual(N["tests"],[18,4698])
        self.assertFalse(N["live"])
        for name,times in C["cpu_ns"].items():
            self.assertEqual(len(times["samples"]),10)
            self.assertEqual(median(times["samples"]),times["median"])

    def test_reference(self):
        import struct
        from collections import Counter
        widths = Counter()
        digest = sha256()
        positives = 0
        def kernel(extra,rows):
            nonlocal positives
            n = len(rows)
            frame = bytes([extra])+b"".join(struct.pack("<II",s,e) for s,e in rows)
            flags = [int(s-2*e>2*extra) for s,e in rows]
            widths[str(n)] += 1
            positives += sum(flags)
            digest.update(struct.pack("<I",n)+frame+bytes(flags))
            return flags
        self.assertTrue(g.report(kernel)["passed"])
        self.assertEqual(widths,N["widths"])
        self.assertEqual(digest.hexdigest(),N["digest"])
        self.assertEqual(positives,N["positive"])

    @unittest.skipUnless(ROOT and COMPILER,"pinned HIA build")
    def test_native(self):
        import order_guard_native as x
        actual,_ = x.study(Path(ROOT),Path(COMPILER))
        self.assertEqual(actual,N)


if __name__=="__main__":
    unittest.main()
