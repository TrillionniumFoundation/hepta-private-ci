import itertools,json,unittest
import numpy as np
from . import peer_editor as p, peer_eval as r, massive_cell as m


class TestPeer(unittest.TestCase):
    def test_exact_boundary(self):
        v=np.array(list(itertools.product(range(-1,8),repeat=3)),dtype=np.int64)
        for j in range(3):
            d=np.array([p.increment(x,j) for x in v])
            changed=v.copy()
            changed[:,j]+=d
            self.assertTrue((p.choose(changed)==j).all())
            changed[:,j]-=1
            self.assertFalse((p.choose(changed[d>0])==j).any())

    def test_advice(self):
        actual=p.recommend(np.array([[1,1,-1,1],[1,2,2,2],[2,-1,-1,-1],[1,1,2,2]]))
        self.assertEqual(actual.tolist(),[[-1,-1,1,-1],[2,-1,-1,-1],[-1]*4,[-1]*4])

    def test_protect(self):
        a,b=p.inspect(np.array([1,2,-1,-1]),np.array([3,-1,2,3]),np.array([-1,2,2,3]),
                      np.array([0,4,8,12]))
        self.assertEqual(a,dict(gain=1,loss=1,free_loss=1,changes=3))
        self.assertEqual(b,dict(gain=1,loss=0,free_loss=0,changes=1))

    def test_replay(self):
        plan=json.loads((m.HERE/"peer_plan.json").read_bytes())
        w=m.content()[1]
        models=dict(r.versions(w,plan))
        self.assertEqual(np.count_nonzero(models["audited"]!=w),plan["audited"]["accepted"])
        self.assertEqual(np.count_nonzero(models["proposals"]!=w),plan["proposals"]["accepted"])
        stale=plan["audited"]["log"][0].copy()
        for key,bad in (("before",10),("after",13),("digest","0"*64)):
            with self.assertRaises((ValueError,RuntimeError,AssertionError)):
                p.advance(w,dict(stale,**{key:bad}))

    def test_no_evidence(self):
        stats=p.build([()]*20,np.zeros((2,60),dtype=np.int64),True)
        self.assertEqual(stats["accepted"],0)
        self.assertEqual(stats["candidates"],0)

    def test_split(self):
        w=np.zeros((2,60),dtype=np.int64)
        w[0,1]=5
        w[1,2]=5
        a=[(0,),(1,),(1,),(1,)]
        b=[(1,)]*4
        self.assertEqual(p.build(a+b*4,w,True)["accepted"],0)
        self.assertEqual(p.build(a+b*4,w,False)["accepted"],1)
        self.assertEqual(p.build(a*5,w,True)["accepted"],1)
