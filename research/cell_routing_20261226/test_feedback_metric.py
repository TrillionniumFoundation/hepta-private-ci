"""Independent direct solve, controls, disclosure and data checks before scoring."""
from itertools import product
import unittest
import numpy as np

import feedback_metric as fm
import feedback_trial as trial
import menu_direct


class Feedback(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tasks=trial.tasks()

    def test_reference_observation_counts(self):
        for t,width in product(self.tasks,(0,3)):
            y,flags,d=trial.sequence(t,width)
            self.assertEqual([d[k] for k in ("accepted","total","classes")],
                             {"A0":[0,114,38],"B0":[0,215,78],"A3":[521,537,60],
                              "B3":[1495,1532,149]}[t.name+str(width)])
            self.assertTrue(np.array_equal(flags&7,t.sources))
            self.assertTrue(np.array_equal(np.where((flags&7)>0,y,-1),t.y))
            self.assertEqual(d["total"],t.meta["total"]+d["added"])

    def test_selection_is_only_an_offered_index(self):
        options=np.array([[1,2,4],[1,3,0]])
        for ix in (-1,0,1,2):
            r=fm.confirmed(options,np.array([ix,-1]),5)
            self.assertEqual(r.tolist(),[-1 if ix<0 else options[0,ix],-1])
        for bad in (np.array([-2,0]),np.array([3,2]),np.array([0.,1.]),np.array([0,2],np.uint8)):
            self.assertRaises(ValueError,fm.confirmed,options,bad,5)
        for bad in (np.array([[1,1,3]]),np.array([[1,2,5]]),np.array([[0,2,-1]])):
            self.assertRaises(ValueError,fm.confirmed,bad,np.array([1]),5)
        for old,sources,new in (([2],[0],[2]),([1],[2],[3]),([-1],[1],[-1])):
            self.assertRaises(ValueError,fm.combine,*map(np.array,(old,sources,new)),5)

    def test_projection_and_membership_only(self):
        for name,n,c in (("A",11310,10941),("B",3000,2998)):
            x,y,keep,masks=trial.get(name)
            self.assertEqual(x.shape,(n,64))
            self.assertEqual(keep.sum(),c)
            self.assertTrue(np.all(sum(mask.ravel() for mask in masks.values())==1))
            self.assertEqual(y.shape,(n,))

    def test_direct_solution(self):
        for t,width in product(self.tasks,(0,3)):
            (x,y,p),_=trial.train(t,width)
            features=x[:,:63]/np.linalg.norm(x[:,:63],axis=1,keepdims=True)
            k=p.shape[1]
            agg=fm.collect(x,y,k)
            scatter=np.zeros((63,63))
            centers=2*p[:-1].copy()
            for i in range(k):
                block=features[y==i]
                if len(block):
                    r=block-block.mean(axis=0)
                    scatter+=r.T@r
                    centers[:,i]+=block.sum(axis=0)
            np.testing.assert_allclose(scatter,agg.scatter(),atol=2.e-12)
            self.assertGreaterEqual(np.linalg.eigvalsh(scatter)[0],-1.e-11)
            a=np.eye(63)+4*63/len(y)*scatter
            l=np.linalg.cholesky(a)
            proto=np.linalg.solve(l,centers)
            ref=np.linalg.solve(l.T,proto/np.linalg.norm(proto,axis=0))
            np.testing.assert_allclose(ref,fm.fit(x,y,p,[4,.5,0]).w,atol=1.e-12)

    def test_zero_and_proportions(self):
        for t in self.tasks:
            x,y,p=t.examples()
            m=fm.fit(x[:0],y[:0],p,[4,2.,.5])
            np.testing.assert_array_equal(m.act(t.dev)[0],menu_direct.winner(t.dev@p))
            self.assertRaises(ValueError,fm.fit,x,y,p,[4,0.,0.])
            self.assertRaises(ValueError,fm.fit,x,y,p,[4,1.,2.])
            self.assertRaises(ValueError,fm.fit,x,-y-1,p,[4,1.,0.])
            bad=p.copy()
            bad[0,0]=np.nan
            self.assertRaises(ValueError,fm.fit,x,y,bad,[4,1.,0.])

    def test_original_adam(self):
        for t in self.tasks:
            data=t.examples()
            old=menu_direct.fit("bp",*data,None)
            new=fm.gradient(*data,[32,64,16])
            for a,b in zip(old.w.params,new.net.params,strict=True):
                np.testing.assert_array_equal(a,b)
            np.testing.assert_array_equal(old.act(t.dev)[0],new.act(t.dev)[0])

    def test_source_removal(self):
        for t in self.tasks:
            k=t.p.shape[1]
            y,flags,_=trial.sequence(t,3)
            enabled=flags>0
            old=fm.collect(t.x[enabled],y[enabled],k)
            for mask in range(16):
                take=(flags&mask)!=0
                remove=enabled&~take
                new=old.merge(fm.collect(t.x[remove],y[remove],k),-1)
                fresh=fm.collect(t.x[take],y[take],k)
                np.testing.assert_allclose(new.scatter(),fresh.scatter(),atol=3.e-12)
                np.testing.assert_array_equal(new.count,fresh.count)
                x=fm.from_stats(new,t.p,[4,1.,0.])
                z=fm.from_stats(fresh,t.p,[4,1.,0.])
                np.testing.assert_allclose(x.w,z.w,atol=2.e-12)
                np.testing.assert_array_equal(x.act(t.dev)[0],z.act(t.dev)[0])
            self.assertRaises(ValueError,new.merge,new,-2)


if __name__=="__main__":
    unittest.main()
