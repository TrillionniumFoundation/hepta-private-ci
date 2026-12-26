import unittest
import numpy as np

from circuit_fit import hist,route,sample_corrections,sparse,universal
from workflow_world import PAIRS,STAGES,World,rollout,Observations,Examples,rng


class TestCircuit(unittest.TestCase):
    def setUp(self):
        self.env = World(0,2)
        self.bank = Observations(np.zeros((12,6,8),int),np.arange(12)%3)

    def test_actual_steps(self):
        def correct(c,x):
            return self.env.truth(np.full(len(x),c),x)
        plain = rollout(self.env,self.bank,correct,False)
        self.assertEqual(plain,dict(tasks=12,steps=36,completed=12,recovery=0,incorrect=0))
        faulted = rollout(self.env,self.bank,correct,True)
        self.assertEqual(faulted,dict(tasks=12,steps=48,completed=12,recovery=12,incorrect=0))
        def wrong(c,x):
            return (correct(c,x)+1)%4
        lost = rollout(self.env,self.bank,wrong,True)
        self.assertEqual(lost,dict(tasks=12,steps=24,completed=0,recovery=12,incorrect=24))

    def test_visited_only(self):
        def wrong(c,x):
            self.assertEqual(x.shape[1],8)
            return (self.env.truth(np.full(len(x),c),x)+1)%4
        info,labels = rollout(self.env,self.bank,wrong,False,rng(0,5))
        self.assertEqual(info["completed"],0)
        self.assertTrue(set(labels.c)<={0,1})
        self.assertEqual(len(labels.y),12)

    def test_disjoint_merge(self):
        records = self.env.demonstrations()
        a,b = records.take(slice(0,24)),records.take(slice(24,None))
        loc = universal(PAIRS)
        reference = hist(records,loc)
        self.assertTrue(np.array_equal(hist(a,loc)+hist(b,loc),reference))
        self.assertTrue(np.all(reference[::2].sum(axis=(2,3))==128))
        self.assertFalse(reference[1::2].any())
        more,work = sample_corrections(self.env,hist(records.take(slice(0,8*8*STAGES)),loc))
        self.assertEqual(work["tasks"],len(more.c))
        self.assertEqual(len(more.c),96)

    def test_true_pair_is_identifiable(self):
        # Complete support for two active inputs and two independent distractors.
        x = np.zeros((4**4,8),int)
        pair = self.env.inputs[0].tolist()
        other = [i for i in range(8) if i not in pair][:2]
        x[:,pair+other] = np.indices((4,)*4).reshape(4,-1).T
        c = np.zeros(len(x),int)
        label = self.env.truth(c,x)
        h = hist(Examples(c,x,label),universal(PAIRS))
        pick,alt = route(h)
        self.assertEqual(set(PAIRS[pick[0]]),set(pair))
        self.assertTrue(np.array_equal(sparse(h,pick)(0,x),label))
        self.assertEqual(np.mean(sparse(h,alt)(0,x)==label),0.25)

    def test_three_coordinates(self):
        w = World(0,3)
        x = np.zeros((64,8),int)
        x[:,w.inputs[0]] = np.indices((4,)*3).reshape(3,-1).T
        c = np.zeros(len(x),int)
        h = hist(Examples(c,x,w.truth(c,x)),universal(PAIRS))
        self.assertTrue(np.all(h[0].max(axis=2).sum(axis=1)==16))


if __name__=="__main__":
    unittest.main()
