"""Independent checks on development cases, frozen certificates and chosen activations."""
from task import (np,F,BASE,MODEL,E6,CTX,Counter,codec,present,tag,serial,worlds,orbit,
                  DEV,baseline,retime,alternatives,check,deterministic,singleton,
                  HERE,json,Trace,itertools)
from planner import search,choose_member,targets,ahead
from native import (proposal,compile_one,matrices,solve,certify,reload_actor,CLEAN,
                    encoded,MAX,RADIUS,RIDGE)
from robust import compare,plan_lp,eligible
from schedule_scoring import worldscores,shortfall
from audit import reconstruct,source,pmf,check_readout
from certificate import create,NAMES
from edits import OWN
from experiment import E6 as ARCHIVE
import unittest
from unittest.mock import patch


def stream(mid):
    assert 0<mid<1
    def bit():
        nonlocal mid
        mid*=2
        y=int(mid)
        mid-=y
        return y
    return bit


class Laws(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data=worlds.sample(DEV,10,'development')

    def test_prior_decoder(self):
        for stress in (False,True):
            for i in (0,1,3,7):
                p=next(orbit(self.data[i],stress))
                e6,positive,act,strong=targets(p)
                reference=create((i,self.data[i],stress))
                self.assertEqual(e6,present(p))
                for tr,values in zip(e6,reference['rows'],strict=True):
                    for key,tree in [('positive',positive),('mix',act)]:
                        r,=[r for r in tree if tr.path[:len(r.path)]==r.path]
                        pos=1+3*NAMES.index(key)
                        self.assertEqual(values[pos:pos+3],[r.n,float(r.fee),float(r.q)])
                self.assertGreaterEqual(min(compare(p,singleton(e6),singleton(act))),0)
                self.assertGreaterEqual(min(compare(p,singleton(act),singleton(strong))),0)

    def test_causality_and_missing_branches(self):
        p=self.data[0]
        trees=list(alternatives(p))
        for t in trees:
            check(p,t)
        with self.assertRaises(AssertionError):
            check(p,trees[-1][1:])
        with self.assertRaises(AssertionError):
            check(p,trees[-1]+trees[-2])
        with self.assertRaises(AssertionError):
            check(p,(Trace((),F(1),F(1)),))

    def test_pure_and_mixed(self):
        for idx in (1,3,5):
            p=self.data[idx]
            old=targets(p)[3]
            stats={}
            pure,mix=plan_lp(p,old,Counter(),stats)
            self.assertIsNotNone(mix)
            pool=eligible(p,old)
            support=[[pool.index(t),str(w)] for w,t in mix[0]]
            proof=stats['multipliers'],support
            row,batch=reconstruct(p,old,proof)
            self.assertEqual(row['lower'],mix[1][-1])
            self.assertEqual(row['upper'],stats['upper'])
            self.assertEqual(batch,mix[0])
            self.assertLess(row['upper']-row['lower'],F(1,10**9))
            bad=([[-1,3]],support)
            with self.assertRaises(AssertionError):
                reconstruct(p,old,bad)
            if idx==1:
                self.assertIsNotNone(pure)
            if idx==3:
                self.assertIsNone(pure)
                self.assertEqual(row['det'],0)
                self.assertIsNotNone(row['modal'])

    def test_all_signs_match_integrated(self):
        from task import context
        second=context.load_independent(codec.decode(ARCHIVE)['nominal_raw'],31)
        p=self.data[3]
        actions=search(p)[0]
        for law in (OWN,second):
            measured=worldscores(p,law,actions)
            starts=law.initial_mass(p['prior_distance'])
            kernels=[law.transition(t,d) for t,d in zip(p['duration'],p['drive'],strict=True)]
            for name in ('strong','direct','mode_unsafe'):
                truth=Counter()
                calls=0.
                for signs in itertools.product((0,1),repeat=6):
                    v=starts.copy()
                    for mat,z in zip(kernels,signs,strict=True):
                        v=(v@mat)*(law.positive==z)
                    word=dict(enumerate(signs,1))
                    for w,tree in actions[name]:
                        probs,n=pmf(p,tree,word)
                        factor=float(v.sum())*float(w)
                        calls+=factor*float(n)
                        for value,mass in probs.items():
                            truth[float(value)]+=factor*float(mass)
                data,loss=measured[name]
                self.assertAlmostEqual(calls,data[3],places=11)
                for value in truth.keys()|loss.keys():
                    self.assertAlmostEqual(truth[value],loss.get(value,0),places=11)

    def test_tail_cut(self):
        levels=np.array([1.5,1.,-.5])
        x=np.array([[.01,.05,.94],[0.,.01,.99]])
        self.assertTrue(np.allclose(shortfall(levels,x),[1.1,-.2],rtol=0,atol=1e-14))


class Native(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.p=worlds.sample(DEV,4,'development')[-1]
        cls.arms,cls.payloads,cls.stats,_,_=search(cls.p)

    def test_draw_before_state(self):
        batch=self.payloads['direct']
        self.assertGreater(len(batch),1)
        prefix=F(0)
        for (w,d),(q,t) in zip(batch,self.arms['direct'],strict=True):
            self.assertEqual(w,q)
            mid=prefix+w/2
            self.assertIs(choose_member(batch,stream(mid)),d)
            actor=ahead(self.p,stream(mid))
            self.assertEqual(present(self.p,actor),t)
            prefix+=w
        self.assertEqual(prefix,1)
        bad=lambda:True
        with self.assertRaises(ValueError):
            choose_member(batch,bad)
        self.assertEqual(len(self.payloads['single']),1)
        choose_member(self.payloads['single'],bad)

    def test_no_hidden_law(self):
        original=codec.decode
        def bounded(raw):
            result=original(raw)
            self.assertNotIn('nominal_raw',result)
            return result
        with patch.object(CTX,'Oracle',None),patch.object(codec,'decode',bounded):
            actions=search(self.p)[0]
        self.assertEqual(actions,self.arms)

    def test_gradient_and_directions(self):
        for w,t in self.arms['new_rule']:
            ids,A,b=matrices(self.p,t)
            x,stats=solve(A,b,'direct')
            if not stats['trivial']:
                criterion=.5*x@x+.5*np.linalg.norm(np.minimum(A@x-b,0))**2/RIDGE
                self.assertLess(abs(criterion-stats['dual']),1e-6)
            for method in ('direct','gradient','bp'):
                d,receipt=compile_one(self.p,t,method)
                self.assertIsNotNone(d)
                self.assertLessEqual(receipt.get('calls',0),MAX)
                self.assertLessEqual(F(receipt['cost']),RADIUS**2)
                self.assertTrue(receipt['restored'])
                self.assertGreater(receipt['gap'],0)

    def test_input_and_reversion(self):
        for bad in (np.zeros((3,49)),np.ones((4,49)),np.full((4,49),np.nan)):
            with self.assertRaises(ValueError):
                reload_actor(bad)
        actor,receipt=reload_actor(np.zeros((4,49)))
        self.assertEqual(receipt['words'],0)
        self.assertEqual(present(self.p,actor),present(self.p,BASE))
        self.assertEqual(encoded(MODEL),CLEAN)
        changed=next(t for w,t in self.arms['direct'] if t!=present(self.p,BASE))
        self.assertFalse(certify(self.p,changed,np.zeros((4,49)))[0])


class Confirmation(unittest.TestCase):
    def test_frozen(self):
        report=source()
        for label,result in report['results'].items():
            c=result['counts']
            self.assertEqual(report['n'],2048)
            self.assertGreater(c['mixed_found'],0)
            self.assertGreater(c['demonstrated_rng'],0)
            self.assertEqual(result['worst_bound']['missing'],0)
            self.assertGreater(result['worst_bound']['lower'],0)
            self.assertEqual(c['direct_all_attempts'],c['gradient_all_attempts'])
            self.assertEqual(c['direct_all_attempts'],c['bp_all_attempts'])
            for law,row in result['metrics'].items():
                self.assertEqual(row['direct']['actual']['submit'],1.)
                self.assertGreater(row['direct']['e6']['delta']['J'],0)
                self.assertGreaterEqual(row['new_rule']['strong']['delta']['J']+1e-11,
                                        result['worst_bound']['lower'])
                for k in ('direct','gradient','bp','single'):
                    self.assertEqual(row[k]['e6']['worlds']['drop'],0)
                    self.assertEqual(row[k]['e6']['worlds']['more'],0)

    def test_examples(self):
        report=source()
        base=worlds.sample(report['seed'],report['n'],'schedule-compiler')
        for label,r in report['results'].items():
            for k,m in r['examples'].items():
                if m['deltas'] is None:
                    continue
                p=next(orbit(base[m['index']],label=='stress'))
                check_readout(p,m)


if __name__=='__main__':
    unittest.main()
