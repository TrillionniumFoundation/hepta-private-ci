from unittest import TestCase
from . import replay as r


class Native(TestCase):
    def test_gaps(self):
        entry=dict(first=["7/9","T-512"],survey={"1":dict(policy="M7"),"3":dict(policy="T35")})
        payload=dict(results={"price":{"a":entry,"b":dict(entry,first=None)}})
        self.assertEqual(r.chosen(payload),[-1605,-512,35,535])

    def test_code(self):
        a=r.np.zeros(128,dtype=r.np.uint8)
        b=a.copy()
        b[[32,96]]=1
        first=r.d.combine(a,b,r.np.array([-559,-558]),-559)
        second=r.d.combine(a,b,r.np.array([-559,-558]),-558)
        self.assertEqual(first.nonzero()[0].tolist(),[32])
        self.assertEqual(second.nonzero()[0].tolist(),[32,96])
