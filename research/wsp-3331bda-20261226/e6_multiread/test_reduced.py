import unittest
from dataclasses import replace
from reduced import (Trace,F,FAIL,NONE,CTX,next_state,worlds,check,alphabet,Counter,
                     singleton,plan,serial,optimize,compile_public,tag,pairs,
                     essential,depth,support,functions,implement,np,exposures)
from dynamic import audit,tables
from bounded import bound,payoffs
from writer import compile_target,emit
from task import present
from unittest.mock import patch
from inspect_gain import losses


def public(fault=0.):
    p=worlds.sample(173459841,1,'development')[0]
    return dict(p,read_delay=[1]*6,read_price=[.01]*6,failure_probability=fault)


def tree(p,logic):
    """logic(event dictionary) returns a continuation tick (>0) or a string label."""
    def visit(s,path,events):
        what=logic(events)
        if isinstance(what,str):
            return [Trace(path,F(int(what)),F(s['charges']))]
        tick=s['tick']
        assert what>tick
        if s['broken']:
            a=3
        elif s['pending'] is None and tick+p['read_delay'][tick]==what:
            a=2
        else:
            a=1
        if CTX.due_request(p,s,a) is None:
            return visit(next_state(p,s,a,NONE),path+((a,NONE),),events)
        out=[]
        for z in (-1,0,1):
            out.extend(visit(next_state(p,s,a,z),path+((a,z),),{**events,what:z}))
        return out
    ans=tuple(visit(CTX.initial(p),(),{}))
    check(p,ans)
    return ans


def fixed(p,ticks,label):
    def ask(d):
        if not p['failure_probability'] and FAIL in d.values():
            return '0'
        if len(d)==len(ticks):
            return str(int(label(tuple(d.values()))))
        return ticks[len(d)]
    return tree(p,ask)


def dev(i=13):
    p=worlds.sample(173459841,i+1,'dev')[i]
    return dict(p,latency_price=.005,read_price=[.01]*6,read_delay=[1]*6,
                repair_price=.01,failure_probability=0.)


class Chronology(unittest.TestCase):
    def audit(self,p,t):
        k,d,x,pairs,lo,hi=optimize(p,t)
        self.assertEqual((k,d),audit(p,t,x,Counter()))
        return k,d,x,lo,hi

    def test_all_boolean_truth_tables(self):
        p=public()
        for code in range(256):
            def table(x):
                return (code>>(x[0]*4+x[1]*2+x[2]))&1
            t=fixed(p,[1,3,5],table)
            k,d,x,lo,hi=self.audit(p,t)
            self.assertLessEqual(d,min(k,3))

    def test_chronological_test_cost(self):
        p=public()
        # If x3 were available first, two tests would suffice. In time order
        # both x1 and x2 must be held before the selector is delivered.
        t=fixed(p,[1,2,3],lambda x:x[x[2]])
        k,d,x,lo,hi=self.audit(p,t)
        self.assertEqual((k,d),(3,3))
        self.assertEqual(max(a.n for a in x),4)
        self.assertEqual(min(a.n for a,v,n in exposures(p,x)),3)
        self.assertGreater(hi,0)
        self.assertEqual(lo,0)

    def test_adaptation_beats_static(self):
        p=public()
        def choose(d):
            if FAIL in d.values():
                return '1'
            if not d:
                return 1
            a,b=(2,3) if d[1]==0 else (4,5)
            if a not in d:
                return a
            if b not in d:
                return b
            return str(d[a]^d[b])
        t=tree(p,choose)
        k,d,x,lo,hi=self.audit(p,t)
        self.assertEqual((k,d),(5,3))
        self.assertEqual((lo,hi),(0,0))

    def test_genuine_partial_delete(self):
        p=public()
        t=fixed(p,[1,3,5],lambda x:x[2] if x[0]==1 else x[1]^x[2])
        k,d,y,lo,hi=self.audit(p,t)
        self.assertEqual((k,d),(3,3))
        self.assertEqual(lo,0)
        self.assertAlmostEqual(float(hi),.01)
        self.assertEqual({a.ticks for a,v,n in exposures(p,y)},{(1,5),(1,3,5)})

    def test_repair_chronology(self):
        p=public(.25)
        t=fixed(p,[1,3,5],lambda x:x[1]==x[2])
        k,d,y,lo,hi=self.audit(p,t)
        self.assertEqual((k,d),(2,2))
        self.assertAlmostEqual(float(lo),.01)
        self.assertAlmostEqual(float(hi-lo),p['repair_price'])
        self.assertTrue(all(n==1 for _,_,n in pairs(p,t,y)))
        self.assertTrue(any((3,NONE) in b.path for b in y))

    def test_same_date_price_and_budget(self):
        p=dict(public(),read_delay=[1,1,1,2,1,1],read_price=[.05]*4+[.01,.01])
        t=fixed(p,[1,5],lambda x:x[0]^x[1])
        k,d,y,lo,hi=self.audit(p,t)
        self.assertEqual((k,d),(2,2))
        self.assertAlmostEqual(float(lo),.04)
        self.assertEqual(lo,hi)
        self.assertTrue(all(n==0 for _,_,n in pairs(p,t,y)))

    def test_shared_delivery_required(self):
        p=dict(public(),read_delay=[2,1,1,1,1,1],read_price=[.12]+[.01]*5)
        t=fixed(p,[2],lambda x:x[0])
        _,_,y,lo,_=self.audit(p,t)
        self.assertAlmostEqual(float(lo),.11)
        a,b=[next(r for r in w if r.q==0) for w in (t,y)]
        self.assertEqual((a.path[0][0],b.path[0][0]),(2,1))
        # Source-indexed sensor returning 0 then 1 and a true 0 breaks preservation.
        correct=1-float(a.fee)
        changed=-1-float(b.fee)
        self.assertLess(changed,correct)

    def test_supported_fault_branch(self):
        p=public(0.)
        t=fixed(dict(p,failure_probability=.1),[1,3],lambda x:(x[0]==FAIL)^(x[1]==1))
        _,_,y,lo,_=self.audit(p,t)
        self.assertGreater(lo,0)
        broken=dict(p,failure_probability=.1)
        self.assertFalse(np.array_equal(tables(broken,t)[0],tables(broken,y)[0]))
        k,d,z,a,b=self.audit(broken,t)
        self.assertEqual((k,d,a,b),(2,2,0,0))

    def test_conditional_lower_bound(self):
        p=public()
        t=fixed(p,[1,3,5],lambda x:x[2] if x[0] else x[1]^x[2])
        _,_,y,lo,hi=self.audit(p,t)
        leaves=payoffs(p,t,y)
        for d in (F(0),F(1,10),F(1,2)):
            x,w=bound(p,leaves,d)
            self.assertEqual(x,hi*d)
            self.assertEqual(w[()][1],d)
        with self.assertRaises(AssertionError):
            bound(p,leaves,F(1))

    def test_lexicographic_menu(self):
        p=dict(public(),read_delay=[2,1,1,1,1,1],read_price=[0.]*6)
        t=fixed(p,[2,3],lambda x:x[0]^x[1])
        _,_,y,lo,hi=self.audit(p,t)
        self.assertEqual((lo,hi),(0,0))
        self.assertTrue(all(r.path[0]==(1,NONE) for r in y))

    def test_unidentified_outcome(self):
        # If x1==0 the reference returns x2. If x1==1 it returns x3.
        p=public()
        t=fixed(p,[1,3,5],lambda x:x[1+x[0]])
        k,d,y,lo,hi=self.audit(p,t)
        self.assertEqual((k,d),(3,2))
        self.assertEqual({r.ticks for r,g,n in exposures(p,y)},{(1,3),(1,5)})
        truth=tables(p,t)[0].reshape((2,)*6)
        # No fixed set of two arbitrary times can compute it.
        for i in range(6):
            for j in range(i):
                self.assertTrue(any(np.ptp(truth.take(a,i).take(b,j))>0
                                    for a in (0,1) for b in (0,1)))


class Compiler(unittest.TestCase):
    def test_direct_without_solver_gradient(self):
        p=dev()
        arms,_=plan(p)
        self.assertNotEqual(arms['one'],arms['reduced'])
        with (patch('writer.minimize',side_effect=AssertionError),
              patch('native.minimize',side_effect=AssertionError),
              patch.object(CTX,'Oracle',side_effect=AssertionError)):
            job=compile_public(p)
            self.assertEqual('reduced',job.fallback)
            actor=job.activate(p)
            plan0=arms['reduced'][0][1]
            self.assertEqual(exposures(p,present(p,actor)),exposures(p,plan0))

    def test_archive_and_schedule_reject(self):
        p=dev()
        job=compile_public(p)
        with self.assertRaises(ValueError):
            job.activate(dict(p,failure_probability=.25))
        bad=replace(job.choices[0][1],archive='0'*64)
        with self.assertRaises(ValueError):
            replace(job,choices=((F(1),bad),)).activate(p)

    def test_strong_comparison(self):
        p=dev(192)
        target=plan(p)[0]['reduced'][0][1]
        vectors=[]
        for method in ('direct','bp','hard'):
            d,r=compile_target(p,target,method)
            self.assertIsNotNone(d)
            self.assertTrue(r['restored'])
            self.assertGreaterEqual(r['gap'],2**-15)
            self.assertLessEqual(r['l2'],.625)
            vectors.append(d)
        self.assertLess(np.linalg.norm(vectors[0]-vectors[2]),1e-5)

    def test_reject_then_original(self):
        p=dev()
        arms,_=plan(p)
        with patch('writer.compile_target',return_value=(None,{'reason':'forced'})):
            job,notes=emit(p,arms)
        self.assertEqual(present(p,job.activate(p)),arms['e6'][0][1])
        self.assertTrue(all(not r['passed'] for r in notes))

    def test_informative_discard(self):
        from experiment import OWN
        p=dev()
        arms,_=plan(p)
        old,new,d=losses(p,OWN,arms['one'],arms['reduced'])
        self.assertGreater(d['bits'],0)
        self.assertGreaterEqual(d['lost_accuracy'],-1e-11)


if __name__=='__main__':
    unittest.main()
