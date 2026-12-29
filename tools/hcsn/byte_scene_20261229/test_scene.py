"""Independent reference, gate boundaries, causal access and report replay."""
import json,math,tempfile,unittest
from fractions import Fraction as R
from pathlib import Path
import numpy as np
from .model import Cell,Model,stream,Q,KEYS,support,MAIN
from .judge import judge
from .run import DOC,reference
from ..byte_retention_20261229.test_field import wb,rational


def predict(tab,data,y):
    f=s=5/16
    for t,x in enumerate(data):
        e=1/(1+32*wb(tab,data[max(0,t-6):t],x))
        f=f+(e-f)*.75
        d=32 if -.5<e-s<.5 else 16
        s=((d-1)*s+e)/d
    h=data[-6:]
    p=wb(tab,h,y)
    factor=(.375+f*2)*(1+max(0,4*s-1.5)*(1-f))
    for k in range(len(h),1,-1):
        key=h[-k:]
        uses=[data[j] for j in range(k,len(data)) if data[j-k:j]==key]
        if not uses:continue
        n=tab.get(key,({},0,0))[1]
        scale=2**(k-6)
        gain=scale*(.5+32/(64+n))*(.5+2.5/(1+n*scale))*factor
        weights=[gain*(.125+wb(tab,key,v))/(.125+wb(tab,h,v)) for v in uses]
        return (p+math.fsum(a for a,v in zip(weights,uses) if v==y))/(1+math.fsum(weights))
    return p


class Test(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        cls.tab=reference([b'abcd '*50,b'axyzbbccd',b'ABABAXX'])
        cls.m=Model(cls.tab,Path(cls.tmp.name))

    def test_coefficient(self):
        for k in range(2,7):
            for n in (0,1,64,256,99999):
                a,d,q=support(k,n)
                ratio=R(2)**(k-6)
                u=ratio*(R(1,2)+R(32,64+n))
                v=R(1,2)+R(5,2)/(1+n*ratio)
                self.assertEqual(q,rational(u*v*Q))
                self.assertAlmostEqual(a*d,float(u*v),places=14)

    def test_switch(self):
        for f in (0,Q//4,Q):
            for s in (0,Q//2-1,Q//2,Q//2+1,Q):
                for p in (0,1,Q//32,Q):
                    e=rational(R(Q*Q,Q+32*p))
                    next_pair,flag=self.m.step(2*Q*f+s,p)
                    self.assertEqual(flag,int(abs(e-s)>=Q//2))
                    z=R(1,32)*(1+flag)
                    x=rational(R(f+3*e,4))
                    y=rational(s+z*(e-s))
                    self.assertEqual(divmod(next_pair,2*Q),(x,y))
                    b=rational(4*max(R(y)-3*Q//8,0)*R(Q-x,Q))
                    v=rational(R((2*x+3*Q//8)*(Q+b),Q))
                    self.assertEqual(self.m.activation(next_pair),v)

    def test_charge(self):
        for n in (1,385):
            for w in (1,Q,3*Q):
                for g in (1,Q//2,9*Q):
                    for s,h in [(Q,0),(Q//2,Q//8),(0,Q)]:
                        v=rational(R(w*g,Q))
                        self.assertEqual(self.m.mass(n,w,g,s,h),n*rational(R(v*(Q+8*s),Q+8*h)))
        for args in [(386,Q,1,0,0),(2,0,Q,0,Q),(2,Q,10*Q,0,Q)]:
            with self.assertRaises(ValueError):self.m.mass(*args)

    def test_direct(self):
        for seq in [bytes(range(39)),b'abc abc abca aaaa aaaa abc',
                    (b'abxabxabqabbaabx'+bytes([120,0,17]))*3]:
            scores=stream(self.m,seq)
            for j,y in enumerate(seq[1:],1):
                self.assertAlmostEqual(math.exp(-scores[j-1,MAIN]),predict(self.tab,seq[:j],y),places=12)

    def test_order(self):
        prefix=b'abababc abc xyz abc ab'
        c=Cell(self.m)
        for x in prefix:c.consume(x)
        before=c.issue()
        p=np.exp(-np.array([c.score(before,v) for v in range(256)]))
        np.testing.assert_allclose(p.sum(axis=0),np.ones(len(KEYS)),rtol=0,atol=5.e-14)
        self.assertEqual(before,c.issue())
        a=stream(self.m,prefix+b'abc')
        b=stream(self.m,prefix+b'ccb')
        np.testing.assert_array_equal(a[:-3],b[:-3])
        with self.assertRaises(ValueError):c.consume(-1)

    def test_replay(self):
        for name in ('dev','held','udhr'):
            folder=DOC/name
            self.assertEqual(judge(folder),json.loads((folder/'JUDGED.json').read_bytes()))


if __name__=='__main__':
    unittest.main()
