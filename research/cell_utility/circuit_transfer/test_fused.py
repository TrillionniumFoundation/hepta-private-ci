from pathlib import Path
import json
import os
import unittest

import fused_eval as f
import ranked as r


def stable(v):
    return {k:x for k,x in v.items() if k!="timing"}


class Fused(unittest.TestCase):
    def test_all_pairs(self):
        # Exhaustive on each lane, including readout bytes outside [0,52].
        unit = sum(1<<(10*i) for i in range(6))
        high = 512*unit
        for x in range(53):
            for q in range(256):
                u = sum(((x+i)%53)<<(10*i) for i in range(6))
                y = sum(((q-11*i)%256)<<(10*i) for i in range(6))
                s = (u|high)-y
                lt = unit-((s&high)>>9)
                le = unit-(((s-unit)&high)>>9)
                mask = 255*lt
                for i in range(6):
                    a,b = (x+i)%53,(q-11*i)%256
                    self.assertEqual((lt>>(10*i))&1023,int(a<b))
                    self.assertEqual((le>>(10*i))&1023,int(a<=b))
                    self.assertEqual(((u&mask)>>(10*i))&1023,a if a<b else 0)

    def test_maxima(self):
        self.assertLess(512,1024)
        self.assertLess(512*52,1<<16)
        self.assertLess(sum((52*512)<<(20*i) for i in range(3)),1<<64)

    def test_pair(self):
        a,b = [json.loads((r.HERE/file).read_text()) for file in ("fused_local.json","fused_other.json")]
        self.assertEqual(stable(a),stable(b))
        self.assertEqual(a["checked"],16077)
        self.assertEqual(a["simulation"],json.loads((r.HERE/"ranked_local.json").read_text())["simulation"]["output"])

    @unittest.skipUnless(os.getenv("HIA") and os.getenv("CC_HIA"),"pinned HIA required")
    def test_execute(self):
        got = f.verify(Path(os.environ["HIA"]),Path(os.environ["CC_HIA"]))
        self.assertEqual(stable(got),stable(json.loads((r.HERE/"fused_local.json").read_text())))


if __name__=="__main__":
    unittest.main()
