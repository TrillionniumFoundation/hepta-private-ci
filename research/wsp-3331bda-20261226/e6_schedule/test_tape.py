"""Independent checks for the stricter response-by-response proposal."""
from task import (F,np,CTX,NONE,FAIL,Trace,BASE,worlds,present,next_state,check,
                  alternatives,DEV,HERE,json,digest)
from tape import (SEED,N,pairwise,exposures,candidate,enumerate_tapes,compile_pair)
from hard import hard
from influence import derive
from native import reload_actor
import unittest,itertools


def two_reads(p):
    """First result affects the legal branch, but not the final label on clean paths."""
    rows=[]
    for x in (FAIL,0,1):
        first=next_state(p,CTX.initial(p),2,x)
        if x==FAIL:
            rows.append(Trace(((2,x),),F(0),F(first['charges'])))
        else:
            for y in (FAIL,0,1):
                last=next_state(p,first,2,y)
                rows.append(Trace(((2,x),(2,y)),F(int(y==1)),F(last['charges'])))
    check(p,rows)
    return tuple(rows)


def follow(p,tree,tape):
    states,choices,labels=check(p,tree)
    s=CTX.initial(p)
    key=()
    while key not in labels:
        a=choices[key]
        due=CTX.due_request(p,s,a)
        e=NONE if due is None else tape[due-1]
        s=next_state(p,s,a,e)
        key+=((a,e),)
    return labels[key],s['charges'],len(key)+1,3-s['budget']


class Strong(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.p=dict(worlds.sample(DEV,1,'demo')[0],failure_probability=0.,read_delay=[1]*6)

    def test_first_is_unnecessary(self):
        p=self.p
        old=two_reads(p)
        target,value,_=candidate(p,old)
        derived,objective,essential=derive(p,old)
        self.assertEqual((target,value),(derived,objective))
        self.assertEqual(set(essential),{2})
        self.assertGreater(value,0)
        self.assertEqual(target[0].ticks,(2,))
        for t in itertools.product((0,1),repeat=6):
            a=follow(p,old,t)
            b=follow(p,target,t)
            self.assertEqual(a[0],b[0])
            self.assertGreater(a[1],b[1])
            self.assertEqual(a[2],b[2])
            self.assertGreater(a[3],b[3])
        swapped=tuple(Trace(r.path,1-r.q,r.fee) for r in target)
        self.assertIsNone(pairwise(exposures(p,old),exposures(p,swapped)))

    def test_earlier_failure_matters(self):
        p=dict(self.p,failure_probability=.1)
        old=two_reads(p)
        best,value,_=candidate(p,old)
        self.assertEqual(best,old)
        self.assertEqual(value,0)
        output,amount,causes=derive(p,old)
        self.assertEqual((output,amount),(old,0))
        self.assertEqual(set(causes),{1,2})
        for j,record in causes.items():
            u,v=record['first'],record['second']
            self.assertEqual([i+1 for i,(x,y) in enumerate(zip(u,v)) if x!=y],[j])
            self.assertNotEqual(follow(p,old,u)[0],follow(p,old,v)[0])
        for t in alternatives(p):
            analytic=pairwise(exposures(p,old),exposures(p,t))
            try:
                brute,count=enumerate_tapes(p,old,t)
            except AssertionError:
                brute=None
            self.assertEqual(analytic,brute)

    def test_gradient(self):
        p=self.p
        t=candidate(p,two_reads(p))[0]
        delta,e=hard(p,t)
        self.assertIsNotNone(delta)
        self.assertLessEqual(e['calls'],2048)
        actor,receipt=reload_actor(delta.reshape(4,49))
        self.assertTrue(receipt['restored'])
        self.assertEqual(present(p,actor),t)

    def test_replay(self):
        report=json.loads((HERE/'tape.json').read_bytes())
        self.assertEqual(report['n'],N)
        self.assertEqual(report['seed'],SEED)
        self.assertEqual(report['pins'],json.loads((HERE/'tape_frozen.json').read_bytes()))
        for name,h in report['pins'].items():
            self.assertEqual(digest(HERE/name),h)
        for key,r in report['panels'].items():
            self.assertGreater(r['counts']['changed'],0)
            self.assertGreater(r['bound']['rule'],0)
            for law in ('learned','independent'):
                delta=r[law]['rule']['delta']
                self.assertAlmostEqual(delta['accuracy'],0,places=10)
                self.assertGreaterEqual(delta['J']+1e-11,r['bound']['rule'])
            idx=r['first']['index']
            p=worlds.sample(SEED,idx+1,'tape-public')[-1]
            if key=='no_failure':
                p=dict(p,failure_probability=0.)
            plans,counts,_=compile_pair(p)
            self.assertEqual(counts['changed'],1)
            self.assertAlmostEqual(r['first']['bound'],counts['lower']/10**12)
            v=0
            for (w,t),(u,z) in zip(plans['strong'],plans['rule'],strict=True):
                self.assertEqual(w,u)
                replies=(0,1,FAIL) if p['failure_probability'] else (0,1)
                for tape in itertools.product(replies,repeat=6):
                    a=follow(p,t,tape)
                    b=follow(p,z,tape)
                    self.assertEqual(a[0],b[0])
                    self.assertTrue(all(x>=y for x,y in zip(a[1:],b[1:],strict=True)))
                    v+=1
            self.assertGreater(v,0)

    def test_explanation(self):
        info=json.loads((HERE/'influence.json').read_bytes())
        for k,h in info['source'].items():
            self.assertEqual(digest(HERE/k),h)
        for key,row in info['panels'].items():
            self.assertEqual(sum(row['dates'].values()),row['counts']['improved'])
            summary=row['impossible']
            self.assertGreaterEqual(len(summary['witness']),2)
            for i,m in summary['witness'].items():
                self.assertNotEqual(m['first_label'],m['second_label'])
                self.assertEqual([j+1 for j,(a,b) in enumerate(zip(m['first'],m['second']))
                                  if a!=b],[int(i)])


if __name__=='__main__':
    unittest.main()
