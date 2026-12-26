from fractions import Fraction
from hashlib import sha256
from pathlib import Path
import json
import unittest


class TestCertificate(unittest.TestCase):
    def test_exclusions(self):
        root = Path(__file__).resolve().parent
        doc = json.loads((root/"rays.json").read_bytes())
        for name,digest in doc["pins"].items():
            self.assertEqual(sha256((root/name).read_bytes()).hexdigest(),digest)
        for name,rows,tools,trials in (("airline",4421,2208,431),("retail",16611,8499,1324)):
            self.assertEqual(len(doc[name]),5)
            for key,ref in (("rows",rows),("tools",tools),("trials",trials)):
                self.assertEqual(sum(f[key] for f in doc[name]),ref)
            for f in doc[name]:
                for tag in ("direct","bp"):
                    a = f[tag]
                    self.assertFalse(any(a[k] for k in ("any_menu","correct","tools","exact")))
                    p,q = a["witnesses"]
                    self.assertNotEqual(p["row"],q["row"])
                    self.assertTrue(0<Fraction(p["crossing"])<=Fraction(q["crossing"]))
                    self.assertEqual(q["crossing"],a["scale"])
                    self.assertEqual(float(Fraction(a["scale"])),a["upper"])
