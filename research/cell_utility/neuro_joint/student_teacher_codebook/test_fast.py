from unittest import TestCase

from . import fast as f


class Bundled(TestCase):
    def test_bundle(self):
        fixed,lookup=b"fixed",b"table"
        for key in ("PXA1","PXT1","PXL1"):
            bundle=f.bundle(key,lookup,fixed)
            self.assertEqual(bundle["kernel.so"],lookup)
            self.assertEqual("fixed.so" in bundle,key!="PXA1")
            self.assertEqual("native.py" in bundle,key!="PXA1")
            self.assertFalse(any(name.endswith(".json") for name in bundle))
            self.assertTrue(all(name in bundle for name in ("formula.py","bounds.py","fast_child.py")))
