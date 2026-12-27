"""Grammar and actual multi-process synthetic delivery checks, no benchmark read."""
from itertools import product
import os
import unittest

from ..inventory.codec import bare
from .rank import grammar, ordinal, receipt, verify


class Codec(unittest.TestCase):
    def test_rank(self):
        for m in (1, 2, 3):
            for k in range(6):
                seen = 0
                for prefix in product(range(2*m+1), repeat=k):
                    xs = (*prefix, 0)
                    try:
                        bare(xs, m)
                    except ValueError:
                        with self.assertRaises(ValueError):
                            ordinal(m, k+1, answer=xs)
                        continue
                    data = ordinal(m, k+1, answer=xs)
                    self.assertEqual(int.from_bytes(data, "big"), seen)
                    self.assertEqual(ordinal(m, k+1, wire=data), xs)
                    seen += 1
                self.assertEqual(seen, grammar(m)[0](k, 0, 0))

    def test_boundaries(self):
        for xs in ((1,)+(15,)*15+(0,), (1,)*64+(0,), (1,)*64+(15, 0, 1, 0)):
            for mode in ("U", "J"):
                data = receipt(mode, xs, 14, 18, True)
                verify(mode, data, xs, 14, 18, True)
                for wrong in (data[1:], data+b"\x00", data[:-1]):
                    with self.assertRaises(ValueError):
                        verify(mode, wrong, xs, 14, 18, True)
        for xs in ((1,)+(15,)*16+(0,), (1,)*65+(0,), (0, 15, 0)):
            with self.assertRaises(ValueError):
                ordinal(14, len(xs), answer=xs)


@unittest.skipUnless("HEPTA_CELL_BIN" in os.environ, "SDK + worker")
class Sdk(unittest.TestCase):
    def test_trial(self):
        from tempfile import gettempdir
        from .run import trial
        from ..capacity.policy import ARMS
        gettempdir()
        worker = os.environ["HEPTA_CELL_BIN"]
        data = dict(early=[(((1, 2), (1,)),)], late=[((),), (((2, 11),),)], repeat=[(((10,),),)])
        for mode in ("U", "J"):
            summary, series = trial("retail", worker, data, mode)
            for k in ARMS:
                r = summary["routes"][k]
                self.assertEqual(len(series[k]), 4)
                self.assertEqual(r["wire"]["T"][0], 4 if k in "SHX" else 2)
                self.assertEqual(r["wire"]["C"][0], 4)
                self.assertEqual(r["wire"]["R"][0], 1)
                self.assertEqual(r["stats"].get("flag0", 0), dict(H=4, X=1, S=1).get(k, 0))
                self.assertEqual(r["used"], sum(x+y for _, x, y in r["wire"].values()))
