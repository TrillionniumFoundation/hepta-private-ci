import os
import unittest
from pathlib import Path
import json
import tempfile

import numpy as np

import histogram_eval as h
from histogram_eval import r


def stable(v):
    return {k:x for k,x in v.items() if k!="timing"}


class Histogram(unittest.TestCase):
    def test_distribution(self):
        rng = np.random.default_rng(97304)
        for j in range(300):
            n = 256+j%257
            mask = (np.arange(512)<n).astype(np.int32)
            p = rng.integers(0,17,512)
            x = p+rng.integers(0,8177,512) if j%2 else None
            self.assertEqual(h.hist_ref(p,x,mask),r.reference(p,x,mask))
            self.assertEqual(h.strip(r.packet(p,x,mask)),h.frame(p,x,mask))

    def test_unrepresentable(self):
        a = np.ones(512,np.int64)
        for p,x,k in ((-a,a,a),(a,a*65536,a),(a,a,a*256),(a,a.astype("u4"),a)):
            with self.assertRaises(ValueError):
                h.frame(p,x,k)

    def test_stability(self):
        a,b = [json.loads((r.HERE/file).read_text()) for file in ("histogram_local.json","histogram_other.json")]
        self.assertEqual(stable(a),stable(b))
        self.assertEqual((a["checked"],a["extra_shapes"]),(12491,14))
        self.assertEqual(a["simulation"],json.loads((r.HERE/"ranked_local.json").read_text())["simulation"]["output"])

    @unittest.skipUnless(os.getenv("HIA") and os.getenv("CC_HIA"),"pinned HIA required")
    def test_boundaries(self):
        args = Path(os.environ["HIA"]),Path(os.environ["CC_HIA"])
        with tempfile.TemporaryDirectory() as tmp:
            native,meta = h.build(*args,Path(tmp))
            ones = np.ones(512,np.int32)
            for v in [0,1,252,253,255,256,257,511,512]:
                p = 16*(np.arange(512)<v).astype(np.int32)
                for x in (p*512,p+7217,8192-16+p,None):
                    self.assertEqual(native.call(h.frame(p,x,ones)),(0,r.reference(p,x,ones)))
        actual = h.verify(*args)
        self.assertEqual(stable(actual),stable(json.loads((r.HERE/"histogram_local.json").read_text())))


if __name__=="__main__":
    unittest.main()
