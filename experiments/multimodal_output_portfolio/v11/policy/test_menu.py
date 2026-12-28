import unittest
from itertools import product
from allocate import *
from integrate import conditional
import owner

class CheckedPacket:
    def __init__(self,raw):
        self.raw=raw
        self.seen=set()
    def __getitem__(self,i):
        self.seen.add(i)
        return self.raw[i]

class Portfolio(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.w=json.loads((HERE/"weights.json").read_bytes())
        cls.enc=restore(WEIGHTS)[1][1]

    def test_hard_count(self):
        rng=np.random.default_rng(9842)
        c=rng.uniform(0.,1.,size=(4,4,3))
        for b in range(4,13):
            a=solve(c,b)
            for j,row in enumerate(c):
                val=min(row[np.arange(4),q].sum() for q in product(range(3),repeat=4) if sum(q)==b-4)
                self.assertAlmostEqual(val,select(c,a)[j].sum())
        self.assertRaises(ValueError,solve,c,13)

    def test_random_ties(self):
        rng=np.random.default_rng(1301)
        u=rng.integers(1,4,(64,4,4)).astype(float)
        u/=u.sum(2,keepdims=True)
        y=rng.integers(0,4,(64,4))
        z=joint(u)
        self.assertTrue(np.allclose(z.sum(1),1.))
        self.assertTrue(np.allclose(topk(u),np.sort(z,axis=1)[:,::-1][:,:CAP]))
        truth=y@[64,16,4,1]
        ranks=np.argsort(np.argsort(-z,axis=1,kind="stable"),axis=1)
        self.assertTrue(np.array_equal(ranked(u,y),1+ranks[np.arange(64),truth]))

    def test_visible(self):
        raw=observation([1,3,2,3],3334)
        for m in range(16):
            for permission in (False,True):
                packet=CheckedPacket(raw)
                b,scenes,x=infer(packet,m,self.w,self.enc,permission)
                allowed={i for i in range(4) if (m>>i)&1}
                if b!=-1:
                    self.assertTrue(permission and b not in allowed)
                    allowed.add(b)
                self.assertEqual(packet.seen,allowed)
                self.assertTrue(1<=len(scenes)<=CAP and len(set(map(tuple,scenes)))==len(scenes))
                self.assertTrue(np.all(x[[j for j in range(4) if j not in allowed]]==.25))
                z=joint(x[None])[0]
                self.assertTrue(np.array_equal(SCENES[np.argsort(-z,kind="stable")[:len(scenes)]],scenes))

    def test_exact_integral(self):
        a=np.array([[[.25,.5,0.,.25]]*4])
        for m in range(16):
            p=masked(a,m)
            y=np.array([[1,1,1,1]])
            ok=(m>>np.arange(4))&1
            ys=SCENES[((SCENES==y)|~ok.astype(bool)).all(1)]
            g=ranked(np.repeat(p,len(ys),axis=0),ys)
            np.testing.assert_allclose(conditional(p,y,np.array([m]))[0],(g[:,None]>K).mean(0))

    def test_conditional_cost(self):
        z=np.array([.3,.22,.17,.11,.07,.045,.04,.035])
        r=np.array([(z*loss(np.arange(1,9),k)).sum()+max(1-z.sum(),0.)*loss(9,k) for k in K])
        np.testing.assert_allclose(r,costs(z))

    def test_receipts(self):
        a=json.loads((HERE/"completed.json").read_bytes())
        d=json.loads((HERE/"owner.json").read_bytes())
        self.assertEqual(a["weights"],owner.sha((HERE/"weights.json").read_bytes()))
        for p in [HERE/"menu.py",HERE/"physical.py",HERE/"observations.py",
                  *(ROOT/name for name in ("sensors.py","language.py","acoustic.py","deliver.py","request.py"))]:
            self.assertEqual(a["sources"][p.name],owner.sha(p.read_bytes()))
        for x,y in zip(a["data"],d["receipts"],strict=True):
            pins,text,pick=owner.wire(a,x)
            self.assertEqual((x["case"],owner.sha(text),pick),(y[0],y[1],y[3]))
        self.assertEqual(d["max_q24_error"],0)

    def test_aggregate(self):
        r=json.loads((HERE/"results.json").read_bytes())
        for group in ("fresh","shift"):
            for m,row in enumerate(r[group]):
                for j,count in enumerate(row["calls"]):
                    self.assertTrue(not count or not (m>>j)&1)
                self.assertAlmostEqual(row["optional"][3],sum(row["calls"])/2048.)
                self.assertLessEqual(row["1"][0],row["dynamic"][0])
                self.assertLessEqual(row["dynamic"][0],row["8"][0])
                self.assertAlmostEqual(row["1"][2],np.log1p(np.expm1(ETA)*(1.-row["1"][0]))/ETA)
        for group in ("fresh","shift"):
            a=json.loads((HERE/"allocated.json").read_bytes())[group]
            for name,r in a.items():
                self.assertAlmostEqual(sum(r["k_by_mask"]),64)
                self.assertLessEqual(a["perfect"]["ce"],r["ce"]+1e-12)

if __name__=="__main__":
    unittest.main()
