from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

import numpy as np

from ..direct_lexical.wire import encode
from ..direct_stream.test_stream import synthetic
from ..transport.frames import HEADER
from .checks import build,cases
from .codec import BASE,CAP,METHODS,RECORDS,TAIL,TYPE,receive,send
from .replay import panel


class Cases(TestCase):
    def test_layout(self):
        slots = {0}
        for index,(a,i,j,b) in enumerate(RECORDS):
            self.assertNotIn(a,slots)
            self.assertIn(i,slots)
            self.assertIn(j,slots)
            self.assertEqual(a==b,index>=16)
            slots.update((a,b))
        self.assertEqual(slots,set(range(170)))
        self.assertEqual(BASE+TAIL+CAP,343)

    def test_invocations(self):
        try:
            import hepta.hia_agent_assembly
        except ImportError:
            self.skipTest("set PYTHONPATH to the checked HIA tree to run native kernels")
        with TemporaryDirectory() as tmp:
            kernels,info,_ = build(Path(tmp))
            self.assertEqual(info["tests"]["native_shapes"],48)
            self.assertEqual(len(info["tests"]["steps"]),9)
            self.assertEqual(info["tests"]["bit_offsets"],list(range(8)))
            self.assertEqual(info["tests"]["byte_offsets"],list(range(8)))
            self.assertEqual(info["tests"]["cases"],42)
            self.assertEqual(info["tests"]["invalid"],321)
            h,_,_ = list(cases())[2]
            v = encode(np.zeros(256),4)
            for method in ("hia","python","c"):
                f = send(method,4,3,h,BASE,v,kernels)
                self.assertEqual(len(f),343)
                self.assertEqual(HEADER.unpack_from(f)[3],TYPE)
                for bad,i,t in ((f[1:],4,3),(f[:-1],4,3),(f+b"x",4,3),(f,2,3),(f,4,2)):
                    with self.assertRaises(ValueError):
                        receive(method,bad,i,t,kernels)
                with self.assertRaises(ValueError):
                    send(method,4,3,h.astype(np.int32),BASE,v,kernels)
            result,_ = panel(synthetic()[:1],kernels)
            for group in result["waves"][0]["frames"].values():
                for row in group:
                    self.assertEqual(len(row),len(METHODS))
                    self.assertEqual(row[-3:],3*[row[-1]])
