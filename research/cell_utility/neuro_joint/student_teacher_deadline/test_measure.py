from unittest import TestCase

from . import measure as v

np=v.np


class Endpoints(TestCase):
    def test_extra(self):
        self.assertEqual(v.wait(9,4).tolist(),[3,2,1,0,3,2,1,0,0])
        times=np.zeros((23,48),dtype=np.int64)
        times[0,31]=54
        self.assertEqual(v.timing(times,23)["delayed"],0)
        self.assertEqual(v.timing(times,23,1)["opportunities_lost"],1)

    def test_padded(self):
        letters=np.random.default_rng(109).integers(0,2,(137,48),dtype=np.uint8)
        with v.compiled() as (exe,cc):
            for width in (21,23,24,125):
                bill,cost=v.exchange(exe,letters,width)
                self.assertEqual(bill["padded"],(-len(letters))%width)
                self.assertEqual(bill["valid_bytes"]+bill["pad_bytes"],bill["wire_bytes"])
