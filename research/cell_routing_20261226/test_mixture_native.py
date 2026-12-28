from pathlib import Path
import json
import unittest
from struct import unpack

from byte_mix import INITIAL
from mixture_native import Machine,checks,scalar
from mixture_replay import MIX

ROOT=Path(__file__).resolve().parent


class PrefixKernel(unittest.TestCase):
    def test_replay(self):
        c=json.loads((ROOT/"mixture_cases.json").read_bytes())
        self.assertEqual(c["digest"],checks(None)["digest"])
        self.assertEqual(c["counts"],{"0":253,"2":64})
        self.assertEqual(c["bounds"],210)
        self.assertEqual(c["image"],Machine.image)
        b=json.loads((ROOT/"native_mixture_build.json").read_bytes())
        self.assertEqual(b["native"]["artifact_sha256"],Machine.image)
        self.assertFalse(b["native"]["fallback_used"] or b["native"]["python_emitter_used"])
        r=json.loads((ROOT/"mixture_replay.json").read_bytes())
        self.assertEqual(r["image"],Machine.image)
        self.assertEqual(r["wire"],"da4172a5bfeb8e86f6dcc94e0bec58c21bb959f9490349162d1d2bd150139e29")
        self.assertEqual(r["anchor"],MIX)
        self.assertEqual(r["positions"],[35129,52498])
        self.assertEqual(r["rows"],2320)

    def test_closed_form_posterior(self):
        a,b=(.25,.5,.125),(.5,.5,1.)
        ab=scalar(INITIAL,[a,b])
        self.assertEqual(ab[0],0)
        self.assertEqual(scalar(INITIAL,[a])[1],ab[1][:32])
        values=unpack("<8d",ab[1])
        self.assertAlmostEqual(values[0]*values[4],sum(w*x*y for w,x,y in zip(INITIAL,a,b,strict=True)))
        for w,x,y,z in zip(INITIAL,a,b,values[5:],strict=True):
            self.assertAlmostEqual(z,w*x*y/(values[0]*values[4]))
        self.assertEqual(scalar(values[1:4],[b])[1],ab[1][32:])
        self.assertEqual(scalar(INITIAL,[a,(.25,0.,.5)]),(2,None))
        self.assertEqual(scalar((0.,0.,0.),[a]),(2,None))


if __name__=="__main__":
    unittest.main()
