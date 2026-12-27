"""Structural, gradient and receipt tests for the frozen portfolio."""
import unittest,itertools
from shared import *
from library import POINTS,smooth,greedy,merit,DX
from route import Registry,link,early,physical,plan,fosd,SAFE
from finite import tail,upper_tail,lower_hit,population,UNIT,FEES,measure,SAVE,ALPHA,N
from study import lock
from scene import plan as older,integrate,OWN

class Static(unittest.TestCase):
    def test_links(self):
        x=((1,-2),)
        p=Trace((),F(1),F(0))
        t=Trace(x,F(1),F(1,10))
        a=Trace(((2,0),),F(0),F(1,8))
        self.assertEqual(link((t,),(p,)),(p,))
        self.assertIsNone(link((t,), (p._replace(q=F(0)),)))
        self.assertIsNone(link((t,), (p._replace(fee=F(1)),)))
        self.assertIsNone(link((t,), (a,)))
        self.assertIsNone(link((t,), (p,a)))
        self.assertIsNone(link((p,), (t,)))
        self.assertIsNone(link((t,), (p,p)))
        # Failure branches are checked even when they have zero measured mass.
        rows=tuple(Trace(((2,z),),F(z!=-1),F(1,64)) for z in (-1,0,1))
        self.assertIsNone(link(rows,(p,)))

    def test_counter(self):
        # Safe, then unsafe, then safe. An early safe ancestor hides an unsafe interior stop.
        root=()
        m=((1,-2),)
        h=m+((2,0),)
        leaf=h+((2,1),)
        tab={root:(.24,1.,1.,[m]),m:(.15,1.,1.,[h]),h:(.05,1.,1.,[leaf]),leaf:(-1.,1.,1.,[])}
        good={root:(F(1),F(3)),h:(F(1,3),F(1))}
        z=try_bias((.1,.18,.28),tab,good)
        self.assertEqual([x[0] for x in z],[.1,.28])
        self.assertEqual(z[1][2],[root])

    def test_smooth(self):
        rng=np.random.default_rng(721)
        A=rng.random((12,720))
        u=np.array([.07,.20,.22,.30])
        f,g=smooth(A,u,.011,.04)
        for i,y in enumerate(np.eye(4)*1e-7):
            lo=smooth(A,u-y,.011,.04)[0]
            hi=smooth(A,u+y,.011,.04)[0]
            self.assertAlmostEqual((hi-lo)*5.e6,g[i],places=6)

    def test_greedy(self):
        rng=np.random.default_rng(17)
        A=rng.random((23,11))
        ids,gains,upper=greedy(A)
        best=max(merit(A,list(c)) for c in itertools.combinations(range(11),8))
        self.assertLessEqual(best,upper+1.e-12)
        self.assertGreaterEqual(merit(A,ids),best*(1-(7/8)**8)-1.e-12)

    def test_direction(self):
        pressure=sample(TRAIN,32)['stress']
        for p in pressure[:12]:
            nodes=first(p)
            table=integrate(p,nodes,OWN)
            baseline=older(nodes,table,Counter())[0]
            self.assertEqual(tuple(fosd(p,nodes)),tuple(baseline['fosd']))
            labels=target(nodes,())
            pruned=target(nodes,early((),nodes,bounds(p,nodes)))
            self.assertIsNotNone(link(labels,pruned))
            values,e=measure(p,OWN,labels)
            self.assertEqual(sum(values),UNIT)
            self.assertLess(e,len(values))

    def test_exact(self):
        # Grid measure at exact 95% quantile with a tie at the lower value.
        self.assertEqual(tail({FEES:96,2*FEES:4}),F(9,5))
        self.assertEqual(tail({FEES:94,2*FEES:6}),F(2))
        self.assertTrue(upper_tail(0,N))
        self.assertFalse(upper_tail(N//20+1,N))
        self.assertEqual(lower_hit(0,N),0)
        self.assertGreater(lower_hit(1,N),0)
        for k in (1,10,123,N):
            from math import comb
            self.assertLessEqual(ALPHA*comb(N,k)*lower_hit(k,N)**k,1)

    def test_binding(self):
        self.assertEqual(lock(),load('lock.json'))
        summary=load('scores.json')
        seal=load('sealed.json')
        self.assertEqual(seal['env'],tag(lock()))
        self.assertEqual(summary['sealed'],tag(seal))
        self.assertEqual(summary['timing'],tag(load('timing.json')))
        bank=load('bank.json')
        actors=Registry(bank)
        actors.verify(bank)
        self.assertTrue(all(len(k['offsets'])<=8 for k in bank['arms'].values()))
        for label,result in summary['domains'].items():
            chosen=load('choices_'+label+'.json')
            self.assertEqual(tag(chosen),seal['choices'][label])
            self.assertEqual(chosen['total'],N)
            guard=load('d_'+label+'_guard.json')
            self.assertEqual(len(guard),N)
            self.assertEqual(tag(guard),result['guards'])
            self.assertEqual(sum(x[0] for x in guard),N*SAVE*F(result['lower']['calls']))
            for law,s in result['scores'].items():
                paid=load('d_'+label+'_'+law+'.json')
                self.assertEqual(tag(paid),s['series'])
                for (a,b),(c,d),j in zip(paid,guard,chosen['routes']['greedy'],strict=True):
                    self.assertGreaterEqual(min(a-c,b-d),-1)
                    self.assertTrue(0<=j<=8)
                    if not j:
                        self.assertFalse(any((a,b,c,d)))
                for arm in SAFE:
                    self.assertEqual(s['arms'][arm]['losses'],[0,0,0,0])

if __name__=='__main__':
    unittest.main()
