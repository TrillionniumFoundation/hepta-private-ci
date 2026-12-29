"""Exact integer comparisons, a separate dense causal recurrence, and report replay."""
import json,math,tempfile,unittest
from pathlib import Path
from fractions import Fraction
import numpy as np
from .field import Cell,Field,coefficient,Q,ARMS,TREAT,stream
from .judge import judge
from .run import DOC,reference


def rational(x):
    return int(x+Fraction(1,2))


def wb(tab,h,y):
    d,n,_=tab[b'']
    p=Fraction(10*d.get(y,0)+1,10*n+256)
    for k in range(1,len(h)+1):
        if h[-k:] in tab:
            d,n,z=tab[h[-k:]]
            p=(d.get(y,0)+z*p)/(n+z)
    return float(p)


def dense(tab,seen,y):
    # Eagerly evolve all states after each byte. No key lookup in the tested cache.
    h=seen[-6:]
    p=wb(tab,h,y)
    for k in range(len(h),1,-1):
        key=h[-k:]
        choices={seen[i] for i in range(k,len(seen)) if seen[i-k:i]==key}
        if not choices:continue
        n=tab.get(key,({},0,0))[1]
        u={}
        for v in choices:
            b,a=0.,1.
            for j in range(k,len(seen)):
                b*=math.pow(.5,1/256)
                a=1-(1-a)*math.pow(.5,1/32)
                if seen[j-k:j]==key and seen[j]==v:
                    b+=a
                    a/=2
            slow=b/(1<<(6-k))
            weight=slow*(.5+32/(64+n))
            u[v]=weight*(.125+wb(tab,key,v))/(.125+wb(tab,h,v))
        return (p+u.get(y,0))/(1+sum(u.values()))
    return p


class Test(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp=tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.temp.cleanup)
        cls.tab=reference([b'abxac abxabex abe abc',b'abc'*37+b' aabcxyabc yn',bytes(range(256))])
        cls.f=Field(cls.tab,Path(cls.temp.name))

    def test_support(self):
        for k in range(2,7):
            for n in (0,1,63,64,65,128,4096,10**8):
                t=Fraction(128+n,2*(64+n)*2**(6-k))
                self.assertEqual(coefficient(k,n),(float(t),rational(t*Q)))
        for args in ((1,0),(7,0),(4,-1)):
            with self.assertRaises(ValueError):coefficient(*args)

    def test_boundaries(self):
        for b in (0,1,Q//2,Q-1,Q,385*Q):
            for a in (1,Q//2,Q-1,Q):
                for s in (0,1,Q//2,Q):
                    for h in (0,Q//2,Q):
                        r=rational(Fraction(b*a,Q))
                        self.assertEqual(self.f.mass(b,a,s,h),rational(Fraction(r*(Q+8*s),Q+8*h)))
        for wrong in ((385*Q+1,1,0,0),(1,0,0,0),(1,1,Q+1,0),(1,Q,0,-1)):
            with self.assertRaises(ValueError):self.f.mass(*wrong)

    def test_dense(self):
        for seq in [b'abc'*34,bytes([0])*60+b'x'+bytes([0])*35,
                    b'abxabexabxabcyabxabxabxabcxyabc '+b' aabcabc'*6]:
            rows=stream(self.f,seq)
            for j in range(1,len(seq)):
                self.assertAlmostEqual(math.exp(-rows[j-1,TREAT]),dense(self.tab,seq[:j],seq[j]),places=12)

    def test_issue(self):
        history=b'abxabexabcabxabxqabcab'
        c=Cell(self.f)
        for x in history:c.feed(x)
        old=c.issue()
        prob=np.exp(-np.array([c.losses(old,y) for y in range(256)]))
        np.testing.assert_allclose(prob.sum(0),np.ones(len(ARMS)),rtol=0,atol=4e-14)
        self.assertEqual(old,c.issue())
        before=stream(self.f,history+b'A other bytes')
        after=stream(self.f,history+b'Z alternate path')
        np.testing.assert_array_equal(before[:len(history)-1],after[:len(history)-1])
        for seq in [b'x',b'x'*386]:
            with self.assertRaises(ValueError):stream(self.f,seq)

    def test_spikes(self):
        c=Cell(self.f)
        for _ in range(385):c.feed(12)
        self.assertEqual(c.size,5)
        self.assertEqual(sum(len(v) for v in c.fixed.values()),c.size)
        with self.assertRaises(ValueError):c.feed(12)
        c=Cell(self.f)
        for x in (-1,256,False):
            with self.assertRaises(ValueError):c.feed(x)

    def test_development_formula(self):
        search=json.loads((DOC/'SEARCH.json').read_bytes())
        [chosen]=[v['metrics'] for v in search['variants'] if v['id']==search['selected']]
        ref=judge(DOC/'dev')['document']['gain']
        order=[(k,'event') for k in ('whole','128','256')]+[
            (k,v) for v in ('wrong','absent') for k in ('128','256')]
        target=[[ref[k][v][f] for f in search['values']] for k,v in order]
        np.testing.assert_allclose(chosen,target,atol=5e-14,rtol=0)

    def test_replay(self):
        for key in ('dev','held'):
            d=DOC/key
            self.assertEqual(judge(d),json.loads((d/'JUDGED.json').read_bytes()))


if __name__=='__main__':
    unittest.main()
