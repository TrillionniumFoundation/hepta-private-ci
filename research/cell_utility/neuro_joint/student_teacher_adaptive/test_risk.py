from unittest import TestCase

from . import risk as r


class Trial(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.session=r.compiled()
        cls.kernel=cls.session.__enter__()[0]

    @classmethod
    def tearDownClass(cls):
        cls.session.__exit__(None,None,None)

    def example(self,row,steps,gates,q,decisions):
        x=bytearray((r.M+1)*r.W)
        for t in range(r.M+1):
            x[(t+1)*r.W-1]=2
        for t,i,u in decisions:
            x[t*r.W+r.K+i]=u
        base=[0]*(4*r.K+1)
        for key,value in row.items():
            base[key+2*r.K]=value
        packet=r.k.pack(base)
        model=dict(rows=[packet,packet],error=r.S-sum(base))
        return r.solve(self.kernel,bytes(x),model,steps,[(v,v) for v in gates],q)[0]

    def test_contamination_waits(self):
        high=2*r.K
        test=self.example({0:r.S},[0,high],[r.G//8,r.G],r.D,[(0,0,1),(1,0,1)])
        self.assertEqual(test["floor"],r.G)
        self.assertGreaterEqual(test["delayed"],1)
        self.assertEqual(test["weights"][0],0)
        self.assertGreater(test["weights"][1],r.G-100)

    def test_support(self):
        high=2*r.K
        test=self.example({high:r.S},[high],[r.G//8,r.G],r.D,[(0,0,1),(1,0,1)])
        self.assertEqual(test["floor"],r.G//8)
        self.assertEqual(test["delayed"],0)
        self.assertGreater(test["weights"][0],r.G-100)

    def test_mixture(self):
        high=2*r.K
        case=self.example({0:r.S//2,high:r.S//2},[0,high],[r.G,r.G//2],r.D//2,[(0,0,1),(1,0,1)])
        self.assertEqual(case["floor"],r.G*27//32)
        self.assertTrue(all(h-100<=v<=h for h,v in zip([r.G*3//4,r.G*3//16],case["weights"])))
