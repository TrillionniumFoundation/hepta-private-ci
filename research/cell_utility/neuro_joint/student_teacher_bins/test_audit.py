from unittest import TestCase
from . import audit as a
from . import design as d


class Independent(TestCase):
    def test_noncanonical(self):
        cuts=[1,2,3]
        scores=[-1]*16
        body=d.encode(cuts,cuts,scores,13)
        def record(x):
            return dict(packet=x.hex(),shape=[4,4],width=13,digest=a.sha256(x).hexdigest())
        edges,values=a.unpack(record(body))
        self.assertEqual(values,scores)
        self.assertEqual(edges,[[-1070,-1069,-1068]]*2)
        with self.assertRaises(ArithmeticError):
            a.unpack(record(body[:-1]+b"\1"))

    def test_direction(self):
        base=a.Q(2563,2560)
        for j in [-2047,-3,-1,0,1,3,2048]:
            x,y=a.power(base,j)
            self.assertTrue(x<=a.S*base**j<=y)

    def test_rows(self):
        sample=[[a.c.T]*4]+[[0]*4]*2140
        result=a.path_laws(sample,[[-1070,10,20]]*2)
        self.assertTrue(all(row==[a.c.T*a.c.T]+[0]*15 for _,row in result))
