from unittest import TestCase

from . import replay as r


class Receipt(TestCase):
    def test_encoding(self):
        old=bytes(2*r.t.a.N)+bytes(range(250))
        updated=old[:-2]+b"\x00\x01"
        result=r.release(old,updated,b"\x00\x00\x40\x00")
        self.assertEqual(result["changes"]["bytes"],250)
        self.assertEqual(result["full"]["bytes"],len(updated)+4)
        with self.assertRaises(ValueError):
            r.release(old,updated[:-1],b"")

    def test_activity(self):
        new=r.np.zeros((6,64),dtype=r.np.uint8)
        old=new.copy()
        new[0:3,2:6]=2
        old[2:4,8:12]=2
        self.assertEqual(r.switches(new.ravel(),old.ravel()),dict(added=2,dropped=1,both=1,neither=2))
