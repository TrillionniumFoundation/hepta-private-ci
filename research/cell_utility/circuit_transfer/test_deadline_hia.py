from fractions import Fraction as F
from hashlib import sha256
import json
import os
from pathlib import Path
import tempfile
import unittest
import deadline_hia as h


class DeadlineMachine(unittest.TestCase):
    def test_snapshots(self):
        x,y = [json.loads((h.HERE/("deadline_"+part+".json")).read_bytes()) for part in ("local","second")]
        for key in ("native","public","bounds","rejected"):
            self.assertEqual(x[key],y[key])
        self.assertEqual(x["native"]["source"],sha256((h.HERE/"deadline.hia").read_bytes()).hexdigest())
        self.assertEqual(x["bounds"]["records"],227*3*4097)
        self.assertEqual(x["public"]["records"],12528*9)
        self.assertEqual(x["rejected"],91)
        z = json.loads((h.HERE/"deadline_replay.json").read_bytes())
        for name,rec in y["original"].items():
            self.assertEqual(z[name]["population"],rec["worlds"])
            self.assertEqual(z[name]["read"],rec["actions"]["2"])
            self.assertEqual(rec["calls"],rec["n"]+8*z[name]["read"])

    def test_margin(self):
        self.assertGreater(F(1,81920*800),6*h.d.GUARD)
        for f in h.d.FAIL:
            for u in range(14,241):
                for b in (0,2445,3040,3636,4096):
                    gross = (20-f)*b*(5600+5*u)
                    cost = (20-f)*19660800+(48+6*u)*81920
                    self.assertEqual(h.d.lower(u,b,f)[0]>0,gross>cost)

    @unittest.skipUnless(os.environ.get("HIA") and os.environ.get("CC_HIA"),"HIA version not set")
    def test_native(self):
        x = json.loads((h.HERE/"deadline_local.json").read_bytes())
        with tempfile.TemporaryDirectory() as tmp:
            kernel,meta = h.build(Path(os.environ["HIA"]),Path(os.environ["CC_HIA"]),Path(tmp))
            self.assertEqual(meta["object"],x["native"]["object"])
            self.assertEqual(h.all_bounds(kernel),x["bounds"])
            stats,raw = h.domain(kernel)
            self.assertEqual(stats,x["public"])
            self.assertEqual(h.vector(raw),h.scalar(raw))
            self.assertEqual(h.invalid(kernel),x["rejected"])
