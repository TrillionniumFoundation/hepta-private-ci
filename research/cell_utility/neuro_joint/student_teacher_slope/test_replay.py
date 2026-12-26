from unittest import TestCase
from . import replay as r


class Native(TestCase):
    def test_gaps(self):
        entry=dict(first=["7/9","T-512@-8"],survey={"1":dict(label="M0"),"3":dict(label="T35")})
        payload=dict(results={"a":entry,"b":dict(entry,first=None)})
        self.assertEqual(r.chosen(payload,[-1605,35,535]),[(-1605,0),(-512,-8),(35,0),(535,0)])
        for word in ("M11","T-23@0","Y4@2","T-1606","T0@8"):
            with self.assertRaises((ValueError,ArithmeticError)):
                r.params(word)

    def test_time(self):
        a=r.np.zeros(192,dtype=r.np.uint8)
        b=a.copy()
        b[[32,96]]=1
        cfg=(r.np.array([-560,-560,536]),r.np.array([1,7,0]))
        for k,expected in ((6,[96]),(-6,[32]),(0,[32,96])):
            result=r.d.combine(a,b,cfg,-560,k)
            self.assertEqual(result.nonzero()[0].tolist(),expected)
