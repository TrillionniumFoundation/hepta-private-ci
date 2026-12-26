import json
from fractions import Fraction as F
import os
from pathlib import Path
import unittest

import terminal_region as region
import terminal_reference as ref
import terminal_exact as exact
import terminal_run as run
import registered_native as patch
import struct
import tempfile

HERE = Path(__file__).resolve().parent


class Terminal(unittest.TestCase):
    def test_round(self):
        for w in [0,1,(1<<52)-1,1<<52,ref.ONE,ref.ONE+1,0x7fefffffffffffff]:
            for sign in (0,ref.SIGN):
                x = ref.value(w|sign)
                self.assertEqual(ref.nearest(x,bool(sign)),w|sign)
        self.assertEqual(ref.nearest(F(1,1<<1075)),0)
        self.assertEqual(ref.nearest(-F(3,1<<1075)),ref.SIGN+2)
        self.assertEqual(ref.nearest(1+F(1,1<<53)),ref.ONE)
        self.assertEqual(ref.nearest(1+F(3,1<<53)),ref.ONE+2)
        self.assertEqual(ref.mul(ref.SIGN,ref.ONE),ref.SIGN)
        self.assertEqual(ref.add(ref.SIGN,ref.SIGN),ref.SIGN)
        self.assertEqual(ref.add(ref.SIGN,0),0)

    def test_risk(self):
        self.assertEqual(run.example()["exact_stop_minus_call"],"1/20")
        q = (0x3fc2492492492492,0,0)
        self.assertEqual(ref.machine(*q)[-1],0)
        self.assertEqual(ref.real(*map(ref.value,q))[1:],(4,F(1,1<<54)))
        self.assertEqual(exact.exact(struct.pack("<3Q",*q)),4)
        self.assertEqual(exact.exact(struct.pack("<3d",.5,2.,-1.)),0)

    def test_corridor(self):
        v = json.loads((HERE/"terminal_region.json").read_bytes())
        for method,candidate in v["cohorts"]["selection"].items():
            self.assertNotEqual(candidate["region"]["verdict"],"nonempty")
        a = v["cohorts"]["train"]["offset_eta_original_train"]
        self.assertLess(a["above_stop"],0)
        self.assertGreater(a["gain"],0)
        self.assertAlmostEqual(a["region"]["call_price_supremum"],0.016628297589547276)
        self.assertEqual(region.region((1,2,1),(1,2,1))["verdict"],"baseline_tie")
        self.assertEqual(region.region((1,2,1),(F(1,4),1,2))["verdict"],"empty")

    @unittest.skipUnless(os.getenv("REGION_DATA"),"published cohort summaries")
    def test_published(self):
        self.assertEqual(region.audit(Path(os.environ["REGION_DATA"])),
                         json.loads((HERE/"terminal_region.json").read_bytes()))

    @unittest.skipUnless(os.getenv("P641") and os.getenv("HIA") and os.getenv("CC_HIA"),
                         "pinned runtime kernel and HIA")
    def test_p641(self):
        with tempfile.TemporaryDirectory() as folder:
            engine,info=patch.build(*(Path(os.environ[k]) for k in ("HIA","CC_HIA","P641")), Path(folder))
            smoke=json.loads((HERE/"registered_smoke.json").read_bytes())
            self.assertEqual(patch.smoke(engine),smoke["rejections"])
            for k in ("compiler","toolchain","source","wire","object"):
                self.assertEqual(info[k],smoke["native"][k])
