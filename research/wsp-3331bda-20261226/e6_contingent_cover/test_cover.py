"""Check envelope, common-law counterexamples and the actual E6 support."""
import unittest
from copy import deepcopy
from pool import *
from matrix import Constraints,M
from ordered import Ordered
from rounds import solve,refine,reduced
from witness import verify_negative,verify_positive,expose
from pareto import verify as pareto_check,anchor
from scalar import permits
from screen import pins,ARMS

def read(name):
    return json.loads((HERE/name).read_text())

class TestCover(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        records={}
        for group,i,p,old,batch,goal,item in incidents():
            records[group,i]=(Constraints(p,old,batch),goal,item)
            if i==6:
                break
        cls.cases=records

    def test_binding(self):
        a=read('plans.json')
        self.assertEqual(a['frozen'],tag(pins()))
        self.assertEqual(a['frozen'],digest(HERE/'frozen.json'))
        self.assertEqual(encoded(MODEL),CLEAN)
        for label,k in a['panels'].items():
            self.assertEqual(k['costs'],tag(read('cost_'+label+'.json')))
            self.assertEqual(k['decisions'],tag(read('decisions_'+label+'.json')))
            x=read('score_'+label+'.json')
            self.assertEqual(x['seal'],tag(a))
            self.assertEqual(k['actions']['edit'],k['actions']['bp'])
            for v in x['score'].values():
                for mode in ('clean','wide'):
                    for arm in ARMS:
                        self.assertEqual(v[mode][arm]['losses'],0)
                        self.assertGreaterEqual(v[mode][arm]['dJ'],k['lower'][arm]-1.e-10)

    def test_occupancy(self):
        for s,goal,item in self.cases.values():
            self.assertEqual(len(s.trees),s.flow.size())
            self.assertLessEqual(s.flow.count(),len(s.batch))
            self.assertGreater(s.flow.count(),1)
            for j in item['bad']:
                d=expose(s,j)
                self.assertEqual(d['rank'],len(s.batch))
                self.assertGreater(F(d['mass']),0)

    def test_ordered(self):
        s,goal,item=self.cases['iid',63]
        j=anchor(s,item)
        self.assertEqual(j,14)
        x=[M*int(i==j) for i in range(s.n)]
        self.assertLess(s.direct(x),goal)
        ok,proof=Ordered(s).fixed(s.A[:,:,:,j],goal)
        self.assertTrue(ok)
        self.assertGreater(len(proof['moves']),0)
        verify_positive(s,s.A[:,:,:,j],1,proof,goal)
        bad=deepcopy(proof)
        bad['moves']=[]
        with self.assertRaises(AssertionError):
            verify_positive(s,s.A[:,:,:,j],1,bad,goal)

    def test_requires_mix(self):
        s,goal,item=self.cases['iid',450]
        test=Ordered(s)
        for i in range(s.n):
            ok,d=test.fixed(s.A[:,:,:,i],goal)
            self.assertFalse(ok)
            self.assertLess(verify_negative(s,i,d,goal),goal)
        ids=[s.idx[t] for j,(w,t) in enumerate(s.batch) if j not in item['bad']]
        lo,x,dual=solve(s,ids)
        self.assertLess(lo,goal)
        self.assertEqual(s.direct(x),lo)
        self.assertLessEqual(lo,F(dual['high']))
        ok,ev=test.fixed(s.costs(x),goal,M)
        self.assertTrue(ok)
        self.assertGreaterEqual(verify_positive(s,s.costs(x),M,ev,goal),goal)

    def test_witness_two(self):
        s,goal,item=self.cases['near',6]
        test=Ordered(s)
        m=0
        for j in range(s.n):
            ok,d=test.fixed(s.A[:,:,:,j],goal)
            self.assertFalse(ok)
            if d['kind']=='two':
                m+=1
                self.assertLess(verify_negative(s,j,d,goal),goal)
                bad=deepcopy(d)
                bad['weight']='1'
                with self.assertRaises(AssertionError):
                    verify_negative(s,j,bad,goal)
        self.assertEqual(m,25)

    def test_rounding(self):
        s,goal,item=self.cases['near',6]
        test=Ordered(s)
        ids=[s.idx[t] for j,(w,t) in enumerate(s.batch) if j not in item['bad']]
        lo,x,d=solve(s,ids)
        ok,v=test.fixed(s.costs(x),goal,M)
        self.assertFalse(ok)
        self.assertGreater(F(v['upper'])-goal,-F(1,10**10))
        y,extra=refine(test,x,ids,goal)
        self.assertEqual(sum(abs(a-b) for a,b in zip(x,y,strict=True)),2)
        self.assertEqual(sum(y),M)
        ok,v=test.fixed(s.costs(y),goal,M)
        self.assertTrue(ok)
        verify_positive(s,s.costs(y),M,v,goal)

    def test_sparse(self):
        s,goal,item=self.cases['iid',63]
        t=s.batch[item['bad'][0]][1]
        self.assertEqual(permits(s.p,t)['remaining'],0)
        d,mask=reduced(Graph(s.p,t))
        self.assertEqual(len(mask),196)
        self.assertLessEqual(np.count_nonzero(d),196)
        self.assertEqual(encoded(MODEL),CLEAN)

    def test_totals(self):
        data=read('witness.json')
        self.assertEqual(sum(x['total'] for x in data),1544)
        self.assertEqual(sum(len(x['pure']) for x in data),9)
        self.assertEqual(sum(len(x['misses']) for x in data),29)
        self.assertEqual(sum(y['one']['remaining'] for x in data for y in x['misses']),0)
        for x in read('pareto.json'):
            key=(x['group'],x['i'])
            if key in self.cases:
                s,goal,item=self.cases[key]
                self.assertEqual(F(x['upper']),pareto_check(s,x['rows'],anchor(s,item),goal))
    def test_dual(self):
        cases=read('pareto.json')
        strict=[a for a in cases if F(a['upper'])<0]
        self.assertEqual(len(strict),13)
        self.assertLess(max(F(a['upper']) for a in strict),-F(9,10**6))
        s,goal,item=self.cases['iid',450]
        a,=[a for a in cases if a['i']==450]
        bad=deepcopy(a['rows'])
        bad[0][0]+=1
        with self.assertRaises(AssertionError):
            pareto_check(s,bad,anchor(s,item),goal)

    def test_next(self):
        import confirm
        self.assertEqual(tag(confirm.envelope()),digest(HERE/'next_frozen.json'))
        proof=read('next_plans.json')
        self.assertEqual(proof['cpu'],digest(HERE/'next_cpu.json'))
        self.assertEqual(proof['source'],tag(confirm.new_panel()))
        self.assertEqual(proof['frozen'],digest(HERE/'next_frozen.json'))
        out=read('next_score.json')
        self.assertEqual(out['plans'],tag(proof))
        for mode in ('edit','bp'):
            self.assertGreaterEqual(proof['lower'][mode+'_next'],proof['lower'][mode])
            self.assertGreaterEqual(out['prices'][mode+'_next']['total_s'],out['prices'][mode]['total_s'])
        for ev in proof['events']:
            if ev['at']=='second':
                self.assertLessEqual(ev['parts'],ev['old'])
                self.assertLessEqual(ev['attempts'],ev['old']+24)
        for laws in out['score'].values():
            for damage in ('clean','wide'):
                for code,m in laws[damage].items():
                    self.assertGreaterEqual(m['delta'],proof['lower'][code]-1.e-10)
                    self.assertEqual(m['losses'],0)

    def test_post(self):
        cases=read('post.json')
        self.assertEqual([8,63,67,81,92],[a['i'] for a in cases])
        for r in cases:
            self.assertEqual(r['edit']['plan'],r['bp']['plan'])
            for m in ('edit','bp'):
                self.assertGreaterEqual(F(r[m]['receipt']['lower']),F(r['goal']))
        self.assertEqual(set(a['edit']['stage'] for a in cases),{'lp','fixed','upper'})

if __name__=='__main__':
    unittest.main()
