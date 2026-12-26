from hashlib import sha256
from unittest import TestCase
from ..reproduce import read
from .replay import HERE,SHARED


class Study(TestCase):
    def test_lock(self):
        data = read(HERE,"results.json")
        for f,h in data["source"].items():
            self.assertEqual(sha256((HERE/f).read_bytes()).hexdigest(),h,f)
        old = read(HERE,"exposed.json")
        self.assertEqual(old["previous_sha256"],sha256((SHARED/"results.json").read_bytes()).hexdigest())
        self.assertEqual(old["fields"],288)
        self.assertEqual(old["trace"],read(SHARED,"results.json")["trace"])
        self.assertEqual(data["seed"],(HERE/"seed.txt").read_text().strip())
        self.assertEqual(data["overlap"],dict(previous=656,unique=1024,last_928=0,common=0))
        self.assertEqual(data["updates"]+data["adoptions"],0)

    def test_primary(self):
        data = read(HERE,"results.json")
        self.assertTrue(data["passed"])
        self.assertEqual(data["changed"]["cells8"],7)
        self.assertEqual(data["changed"]["always"],98)
        for name,d in data["law"].items():
            self.assertTrue(all(d["checks"]["cells8"].values()))
            self.assertGreater(d["primary_minus"]["base"]["J"][0],0)
            self.assertLess(d["primary_minus"]["immediate"]["J"][1],0)
            self.assertFalse(d["checks"]["always"]["calls"])
            self.assertFalse(d["checks"]["always"]["risk"])
            for arm in ("base","always","cells1","cells8","bias_g2","adam","immediate"):
                for lo,hi in d["points"][arm].values():
                    self.assertTrue(0<=hi-lo<1.e-12)
            changes = d["shifts"]["cells8"]["J"]
            loss = int(name=="independent")
            self.assertEqual((changes["up"],changes["down"]),(7-loss,loss))
            self.assertEqual(d["checks"]["immediate"]["mean"],not loss)
