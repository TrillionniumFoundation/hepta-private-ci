"""Tiny synthetic checks, no datasets or external operations."""
from pathlib import Path
import unittest,importlib.util
spec=importlib.util.spec_from_file_location('s',Path(__file__).with_name('select350.py'))
s=importlib.util.module_from_spec(spec)
spec.loader.exec_module(s)
np=s.np

def fixture():
    rng=np.random.default_rng(350)
    xs=[rng.normal(size=(12,4))+k/4 for k in range(4)]
    ys=[np.eye(3)[rng.permutation(12)%3]for _ in xs]
    x=np.concatenate(xs)
    u=x.mean(0)
    sd=x.std(0)
    z=[np.column_stack(((r-u)/sd,np.ones(len(r))))for r in xs]
    centered=[r-1/3 for r in ys]
    blocks=[(len(t),t.mean(0),y.mean(0),(t-t.mean(0)).T@(t-t.mean(0)),(t-t.mean(0)).T@(y-y.mean(0)))
            for t,y in zip(xs,ys)]
    return z,centered,*s.views(blocks,u,sd,q=3)

class Tests(unittest.TestCase):
    def test_moments_and_loss(self):
        z,y,g,b=fixture()
        m=np.arange(15).reshape(5,3)/30
        per=[]
        for i,(a,t) in enumerate(zip(z,y)):
            np.testing.assert_allclose(g[i],a.T@a/12,atol=1e-14)
            np.testing.assert_allclose(b[i],a.T@t/12,atol=1e-14)
            per.append(((a@m-t)**2).mean(axis=0))
        per=np.array(per)
        ref=(per.max(0)+per.mean(0))*.5+s.RIDGE*(m[:-1]**2).sum(0)
        np.testing.assert_allclose(s.objective(g,b,m,2/9),ref,atol=1e-14)
    def test_identical(self):
        _,_,g,b=fixture()
        g[:]=g.mean(0);b[:]=b.mean(0)
        coeff,records=s.robust(g,b)
        ref=np.linalg.solve(g[0]+np.diag([s.RIDGE]*4+[0]),b[0])
        np.testing.assert_allclose(coeff,ref,atol=1e-13)
        self.assertTrue(all(r['steps']==0 for r in records))
    def test_certificate(self):
        z,y,g,b=fixture()
        theta,records=s.robust(g,b)
        for j,item in enumerate(records):
            w=.125+.5*np.asarray(item['dual_mix'])
            self.assertAlmostEqual(sum(w),1.)
            self.assertGreaterEqual(min(w),.125)
            a=np.vstack([t*np.sqrt(k/12)for t,k in zip(z,w)]+[np.eye(5)[:4]*np.sqrt(s.RIDGE)])
            c=np.concatenate([t[:,j]*np.sqrt(k/12)for t,k in zip(y,w)]+[np.zeros(4)])
            solution=np.linalg.lstsq(a,c,rcond=None)[0]
            self.assertAlmostEqual(float(np.linalg.norm(a@solution-c)**2),item['lower'],places=12)
            self.assertAlmostEqual(s.objective(g,b,theta,2/9)[j],item['primal'],places=12)
            self.assertGreaterEqual(item['start'],item['primal'])
            self.assertLessEqual(item['gap'],s.TOL)
    def test_dead_feature(self):
        _,_,g,b=fixture()
        g[:,1,:]=0;g[:,:,1]=0;b[:,1]=0
        beta,records=s.robust(g,b)
        np.testing.assert_array_equal(beta[1,:],0.)
        self.assertTrue(all(r['steps']<=s.LIMIT for r in records))
    def test_body(self):
        w=np.zeros((144,19));w[37,11]=3.
        raw=s.body(w,np.arange(19))
        self.assertEqual(len(raw)+144,11164)
        self.assertEqual(s.struct.unpack_from('<f',raw,4*(37*19+11))[0],3.)
        self.assertEqual(s.struct.unpack_from('<f',raw,len(raw)-4)[0],18.)
if __name__=='__main__':unittest.main()
