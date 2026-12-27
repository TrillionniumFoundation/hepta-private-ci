import unittest,os,itertools
from run import *
from solvers import write_sparse

class Cases(unittest.TestCase):
    def test_pins(self):
        t=json.loads((HERE/'results.json').read_text())
        self.assertEqual(t['upstream'],FILES)
        self.assertEqual(t['rev'],REV)
        for k,v in t['pins'].items():self.assertEqual(digest(HERE/k),v)
        for h,d in t['horizon'].items():
            self.assertEqual(d['sparse']['misses'],0)
            self.assertEqual(d['sparse']['storage_flips'],0)
            self.assertLessEqual(d['sparse']['words'][2],9)
            self.assertGreater(d['sparse']['minimum_gap'][0],.9999)
            self.assertAlmostEqual(d['sparse']['s'][1],1)
        for k,d in t['superposition'].items():
            self.assertEqual(d['full']['floor_hits'],64)
            self.assertLessEqual(d['sparse']['words'][2],max(1,int(k)//2))
    def test_gradient(self):
        rng=np.random.default_rng(108)
        for _ in range(12):
            e,d,v,y=rng.normal(size=(4,11)),rng.normal(size=(2,4)),rng.normal(size=(11,29)),rng.integers(2,size=29)
            if np.min(abs(e@v))<1.e-4:continue
            l,a,b=derivatives(e,d,v,y)
            u=rng.normal(size=e.shape);w=rng.normal(size=d.shape)
            h=1.e-6
            f=lambda h:derivatives(e+h*u,d+h*w,v,y)[0]
            self.assertAlmostEqual((f(h)-f(-h))/(2*h),np.sum(a*u)+np.sum(b*w),6)
    def test_sparse(self):
        rng=np.random.default_rng(86753)
        for n in (2,4,9):
            for k in (0,1,3):
                e=rng.normal(size=(n,n+2*k))
                d=rng.normal(size=(2,n))
                for constant in (True,False):
                    y=rng.integers(2,size=n)
                    if constant:d[1]=d[0]+1
                    a,b,lower=write_sparse(e,d,y)
                    self.assertLessEqual(np.count_nonzero(a)+np.count_nonzero(b),n+1)
                    self.assertAlmostEqual(min(lower,1),1.)
                    for q in itertools.product(range(2),repeat=k):
                        p=np.zeros((k,2))
                        p[np.arange(k,dtype=int),list(q)]=1
                        v=np.vstack((np.eye(n),np.tile(p.reshape(-1,1),(1,n))))
                        z=(d+b)@np.maximum(0,(e+a)@v)
                        self.assertGreaterEqual(float(((z[1]-z[0])*(2*y-1)).min()),1-1.e-9)
    def test_support(self):
        rng=np.random.default_rng(2967)
        for _ in range(16):
            E=abs(rng.normal(size=(2,4)));D=rng.normal(size=(4,2))
            a,p=decoder(E,D)
            self.assertLessEqual(np.linalg.matrix_rank(a['rank1']),1)
            self.assertAlmostEqual(np.linalg.norm((a['full']+D)@E-np.eye(4))**2,2)
            goal=(np.eye(4)-D@E).ravel()
            basis=np.stack([(m@E).ravel() for m in np.eye(8).reshape(-1,4,2)],axis=1)
            for ix in itertools.combinations(range(8),2):
                X=basis[:,ix];beta=np.linalg.lstsq(X,goal,rcond=None)[0]
                val=np.linalg.norm(goal-X@beta)**2
                self.assertGreaterEqual(val+1.e-10,np.linalg.norm((a['sparse']+D)@E-np.eye(4))**2)
    def test_unsupported(self):
        with self.assertRaises(ValueError):decoder(-np.eye(2),np.eye(2))
        with self.assertRaises(ValueError):delay(np.ones((3,3)),np.ones((3,2)),2)
        with self.assertRaises(ValueError):write_sparse(np.ones((1,1)),np.ones((2,1)),[0])
    def test_sources(self):
        root=os.environ.get('WEIGHTBENCH_DIR')
        if not root:self.skipTest('set WEIGHTBENCH_DIR')
        net,env=sources(Path(root))
        self.assertAlmostEqual(readout(net,0,8)['full']['s'],1.)
        self.assertEqual(control(env,0,4)['sparse']['misses'],0)
if __name__=='__main__':unittest.main()
