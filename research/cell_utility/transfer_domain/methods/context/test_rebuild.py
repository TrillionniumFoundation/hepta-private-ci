import json
import unittest

from .fit import HERE,N


class Rebuild(unittest.TestCase):
    def test_readback(self):
        primary = json.loads((HERE/"frozen.json").read_bytes())
        audit = json.loads((HERE/"independent.json").read_bytes())
        self.assertEqual(set(audit["heads"]),set(primary["heads"]))
        for k,x in audit["heads"].items():
            self.assertEqual(x["weights"],primary["heads"][k]["weights"])
            self.assertLess(x["residual"],1e-7)
        self.assertEqual(audit["restored"]["weights"],primary["retained"]["weights"])
        self.assertEqual(primary["restore"]["weights"],primary["retained"]["weights"])
        self.assertEqual(audit["gram_bytes"],8*N*N)
