"""Independent enumeration of empirical suffix rows and dense next-byte distributions."""
import tempfile,unittest,json,math
from pathlib import Path
from fractions import Fraction as R
from .model import ARMS,np,Cell,Model,maturity,stream,Q
from .judge import judge
from .run import DOC,pins


def exact(x):
    return int(x+R(1,2))


def enumerate_all(hist):
    counts=[]
    for k in range(7):
        v=np.zeros(256)
        if k<=len(hist):
            for i in range(k,len(hist)):
                if hist[i-k:i]==hist[len(hist)-k:]:v[hist[i]]+=1
        counts.append(v)
    den=np.asarray(counts)
    lengths=den.sum(axis=1)
    types=(den>0).sum(axis=1)
    events=[]
    for i in range(len(hist)):
        degree=sum(hist[i-k:i+1] in hist[:i] for k in range(1,min(i,6)+1))
        events.append(degree/6)
    def filtered(beta):
        return sum(v*(1-beta)*beta**j for j,v in enumerate(reversed(events)))
    f,s=filtered(.5),filtered(31/32)
    r=math.sqrt(len(hist)/1536)
    alpha=(.25,.5,r,2*r,*[r*(1+.75*e) for e in
            (events[-1]-.25,f-.25,f-sum(events)/len(events),f-s)])
    # Independently follow the remaining continuation count after each observed byte.
    pending=-1
    for b in hist:
        if 128<=b<=191:pending=max(-1,pending-1)
        else:pending=sum(lo<=b<=244 for lo in (194,224,240))
    out=[np.full(256,1/256)]
    for j,z in enumerate((1.,1.,*alpha)):
        p=out[0].copy()
        for k,c in enumerate(den):
            n=lengths[k]
            if not n:continue
            gain=1 if j<2 else (.75 if not k else z*(lengths[k-1]-n)/lengths[k-1])
            p=(gain*c+types[k]*p)/(gain*n+types[k])
        if j and pending>=0:
            mask=np.zeros(256,dtype=bool)
            mask[128:192]=True
            p[mask!=(pending>0)]/=1024
            p/=p.sum()
        out.append(p)
    return np.stack(out)


class Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        cls.m=Model(Path(cls.tmp.name))

    def test_rate(self):
        for t in range(1,385):
            u=maturity(t)
            self.assertLessEqual((2*u-1)**2*1536,4*t*Q*Q)
            self.assertGreater((2*u+1)**2*1536,4*t*Q*Q)
        for t in (0,385,-1,True):
            with self.assertRaises(ValueError):maturity(t)

    def test_tick(self):
        for f in (0,1,Q//2,Q):
            for s in (0,Q//2,Q-1,Q):
                for n in range(7):
                    live=self.m.step(f*2*Q+s,n)
                    ex=exact(R(n*Q,6))
                    a=exact(R(f+ex,2))
                    b=exact(R(31*s+ex,32))
                    self.assertEqual(divmod(live,2*Q),(a,b))
                    y=self.m.rate(live,384)
                    self.assertEqual(y,exact(R(Q,2)*(1+R(3*(a-b),4*Q))))
        for wrong in ((2*Q*Q+Q+1,0),(0,-1),(0,7)):
            with self.assertRaises(ValueError):self.m.step(*wrong)

    def test_interpolation(self):
        for n in [1,4,64,255,384]:
            for p in (0,n,384):
                for d in (1,min(n,256)):
                    for rate in (0,1,7*Q//8):
                        a=exact(R((p-n)*rate,p)) if p else 3*Q//4
                        truth=exact(R(a*n*Q,a*n+d*Q))
                        self.assertEqual(int(Q*self.m.mix(p,n,d,rate)),truth)
        for wrong in [(0,0,0,0),(1,2,1,1),(4,3,4,Q),(0,384,257,0)]:
            with self.assertRaises(ValueError):self.m.mix(*wrong)

    def test_dense(self):
        histories=[b'a',b'abcabcabcab',bytes([129,180]),bytes([224]),bytes([240,154]),
                   b'abccba'*12,'甲乙甲乙丙'.encode(),b'a'*32,bytes(range(28))]
        for seq in histories:
            c=Cell(self.m)
            for x in seq:c.consume(x)
            issued=c.issue()
            probs=np.exp(-np.array([c.score(issued,y) for y in range(256)])).T
            np.testing.assert_allclose(probs.sum(axis=1),np.ones(len(ARMS)),rtol=0,atol=4e-13)
            np.testing.assert_allclose(probs[:-1],enumerate_all(seq),rtol=2e-12,atol=1.e-14)

    def test_order(self):
        h=b'abcabacabcabac'*4
        c=Cell(self.m)
        for x in h:c.consume(x)
        issuance=c.issue()
        original=c.score(issuance,97)
        c.consume(97)
        self.assertEqual(c.score(issuance,97),original)
        np.testing.assert_array_equal(stream(self.m,h+b'XX')[:-2],stream(self.m,h+b'YY')[:-2])
        with self.assertRaises(ValueError):stream(self.m,h*8)

    def test_selection(self):
        dev,held=pins()
        self.assertEqual(len(dev['files']),24)
        self.assertEqual(len(held['files']),40)

    def test_development(self):
        d=DOC/'dev'
        self.assertEqual(judge(d),json.loads((d/'JUDGED.json').read_bytes()))


if __name__=='__main__':
    unittest.main()
