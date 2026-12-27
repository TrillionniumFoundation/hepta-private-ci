"""Independent menu reduction, sparse support, coalescing, fit isolation and pairing tests."""
import unittest
import numpy as np

from massive_capture import plan,reconstruct
from massive_cell import (N,TOTAL,demonstrations,features,infer,judged,linear,
                          respond,train)
from massive_data import FRONT,dataset
from massive_score import buckets,paired
from massive_session import cached


class Constraints(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.task,cls.bank = dataset()

    def test_split(self):
        t = self.task
        self.assertEqual(len(set(r[1] for r in t.examples)),1062)
        self.assertEqual(np.bincount(t.peer[:N]).tolist(),[178]*4)
        self.assertEqual(len(set(t.action[:N])),60)
        self.assertEqual(np.bincount(t.peer[t.repeated],minlength=10).tolist(),[0,0,1,1]+[0]*6)
        self.assertEqual(int(buckets(t)["new"].sum()),1392)
        self.assertEqual(np.bincount(t.action[FRONT:],minlength=60).tolist(),t.doc["samples"]["test"]["quotas"])

    def test_exact_centers(self):
        # Reference by integer summation and direct per-row menu optimization.
        t = self.task
        def best(scores,reference,normalize):
            n = len(reference)
            return max(range(len(scores)),key=lambda j:
                       int(scores[j])*n-sum(int(q[j]) for q in reference)
                       if normalize and n>=2 else int(scores[j]))
        for c in self.bank.values():
            x = c.domain
            s = [sum(map(int,col)) for col in x[:N].T]
            primary = [max(range(18),key=lambda u:N*int(row[u])-s[u]) for row in x]
            self.assertEqual(np.bincount(primary[:N],minlength=18).tolist(),c.record["calibration"])
            refs = [[c.action[i,1] for i in range(N) if primary[i]==j] for j in range(18)]
            actions = []
            for i,row in enumerate(x):
                a = best(row,[],False)
                out = []
                for mode,j in enumerate((a,primary[i])):
                    group = t.groups[j]
                    k = best(c.action[i,mode,:len(group)],refs[j],mode)
                    out.append(group[k])
                actions.append(out)
            self.assertTrue(np.array_equal(c.choices,actions))

    def test_calibration_choice(self):
        rows = np.array([[0,500],[0,500],[0,499]],dtype=np.int32)
        self.assertEqual(plan(rows,rows[:2])[1].tolist(),[0,0,0])
        self.assertEqual(plan(rows,rows[:1])[1].tolist(),[1,1,1])
        self.assertEqual(plan(rows,rows[:0])[1].tolist(),[1,1,1])
        for c in self.bank.values():
            detail = c.action.copy()
            detail[10,0,0] = 1
            with self.assertRaises(ValueError):
                reconstruct(self.task.doc,c.domain,detail)

    def test_support(self):
        t = self.task
        y = t.action[:N]
        proposals = np.tile(y[:,None],(1,3))
        proposals[1::2,1:] = (proposals[1::2,1:]+1)%60
        proposals[::4] = (proposals[::4]+2)%60
        d = judged(proposals,y,t.peer[:N])
        self.assertTrue((d.actions[::4]==-1).all())
        self.assertEqual(d.supporters[:4].tolist(),[0,1,7,1])
        self.assertEqual(len(d.admit(15,7)[0]),3*N//4)
        self.assertEqual(len(d.admit(15,6)[0]),N//4)
        for p,s in [(0,7),(15,0),(16,2),(8,8),(True,True)]:
            with self.assertRaises(ValueError):
                d.admit(p,s)

    def test_direct(self):
        task,bank = self.task,self.bank
        d = demonstrations(task,bank)["center"]
        x = features(bank,"m")
        fit,y = d.admit(15,7)
        z = x[fit]
        a = linear(z,y,60)
        dual = z.T@np.linalg.solve(z@z.T+4*np.eye(len(z)),np.eye(60)[y])
        self.assertLess(np.max(np.abs(a-dual)),1e-10)
        self.assertTrue(np.all(a[:,list(set(range(60))-set(y))]==0))
        self.assertTrue(np.array_equal(respond(x@a,task.owner),(x@a-1e-10*np.arange(60)).argmax(1)))
        for rule in ("ridge","separate","bp"):
            x2 = x.copy()
            x2[N:] = 1e6
            pred = [infer(train(v,fit,y,rule,task.owner),x,task.owner) for v in (x,x2)]
            self.assertTrue(np.array_equal(*pred))
            with self.assertRaises(ValueError):
                train(x,np.array([N]),np.array([0]),rule,task.owner)

    def test_pairs(self):
        a = np.zeros((232,6),dtype=int)
        b = a.copy()
        b[0,1:] = 1
        result = paired(a,a,b)
        self.assertEqual(result["by_source"],[1,231,0])
        self.assertEqual(result["differences"][11],1)
        self.assertEqual(result["losses"],0)

    def test_cache(self):
        t = self.task
        phrases = ["same"]*TOTAL
        a = np.zeros(TOTAL,dtype=int)
        f = cached(phrases,a,t.owner)
        self.assertEqual(f("same",None),t.owner[0])
        self.assertEqual(f("same",t.groups[t.owner[0]]),0)
        with self.assertRaises(ValueError):
            f("same",[1,2])
        a[-1] = 1
        with self.assertRaises(ValueError):
            cached(phrases,a,t.owner)


if __name__=="__main__":
    unittest.main()
