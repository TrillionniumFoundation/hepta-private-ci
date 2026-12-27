"""Independent enumeration of channels, legal mixtures, and exact losses."""
import unittest
from contingent import (Game,R,M,F,NONE,FAIL,channel,transfer,itertools,np,singleton,
                        scaled,HERE,sys)
sys.path.insert(0,str(HERE))
from planning import (worlds,DEV,baseline,retime,compile_tree,check,orbit)
from task import json,tag


def independent(p,g,word,flags):
    """Multiply path probabilities directly as Fractions."""
    out=[]
    for row in g.base:
        q=F(1)
        for j,(_,e) in enumerate(row.path):
            if e==NONE:
                continue
            x=2*g.branch[row.path[:j]]
            f=min(F(1),max(F(0),F(p['failure_probability'])+(1 if flags>>x&1 else -1)*R))
            s=channel(p['reliability'][j])[word[j+1]][1]
            obs=min(F(1),max(F(0),s+(1 if flags>>(x+1)&1 else -1)*R))
            q*=f if e==FAIL else (1-f)*(obs if e==1 else 1-obs)
        out.append(q)
    return out


def utility(row,t,actual):
    r=F(1 if row.q==actual else -1)-row.fee
    return r-F(row.n,100)-5*max(-r-t,0)


def evaluate(p,g,policy,word,t,mass):
    total=F()
    for prob,leaf in zip(mass,g.base,strict=True):
        delta=-utility(leaf,t,word[6])
        for w,tree in policy:
            stop,=[z for z in tree if z.path==leaf.path[:len(z.path)]]
            delta+=w*utility(stop,t,word[6])
        total+=delta*prob
    return total


class Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.p=worlds.sample(DEV,24,'tests')
        cls.g=[Game(p,retime(p,baseline(p)[0])) for p in cls.p]

    def test_endpoint_dp(self):
        g=self.g[7]
        self.assertEqual(len(g.branch),3)
        V=np.asarray(np.random.default_rng(521).integers(-10,11,(2,g.T,g.L)).tolist(),dtype=object)
        vals,bits=g.box.worst(V)
        for w,word in enumerate(g.words):
            table=[]
            for flags in range(1<<(2*len(g.branch))):
                q=independent(g.p,g,word,flags)
                self.assertEqual(q,[F(u,g.box.d) for u in g.box.masses(w,flags)])
                table.append(V[word[6]]@np.asarray(q,dtype=object))
            for k in range(g.T):
                expected=min(row[k] for row in table)
                self.assertEqual(expected,F(vals[w,k],g.box.d))
                self.assertEqual(expected,table[bits[w,k]][k])

    def test_legal_and_same_gain(self):
        g=self.g[14]
        a=g.quantize([.02]*g.K)
        policy=g.mixture(a,M)
        self.assertGreater(len(policy),2)
        v,b=g.box.worst(g.values(a,M))
        for w,word in enumerate(g.words):
            for k,knot in enumerate(g.knots):
                q=independent(g.p,g,word,b[w,k])
                val=evaluate(g.p,g,policy,word,F(knot,g.unit),q)
                self.assertEqual(val,F(v[w,k],M*g.box.d*g.unit))
        with self.assertRaises(AssertionError):
            g.mixture([M]*g.K,M)

    def test_nominal_failure_zero(self):
        g=self.g[9]
        self.assertEqual(g.p['failure_probability'],0)
        self.assertIn(0,g.nom.masses(0))
        self.assertGreater(min(g.box.masses(0,(1<<(len(g.branch)*2))-1)),0)

    def test_separation_and_support(self):
        g=self.g[9]
        candidates=[]
        for choices in itertools.product((-1,0,1),repeat=len(g.nodes)):
            selected={h:y for h,y in zip(g.nodes,choices) if y>=0}
            if any(any(h[:t] in selected for t in range(len(h))) for h in selected):
                continue
            candidates.append([g.index[h]+y for h,y in selected.items()])
        rng=np.random.default_rng(803)
        for s in rng.integers(-20,21,(10,g.K)).tolist():
            self.assertEqual(g.best(s),max(sum(s[j] for j in row) for row in candidates))
        for v in self.g:
            for kernel in (v.nom,v.box):
                a,lo,hi,detail=v.solve(kernel)
                self.assertLessEqual(lo,hi)
                self.assertLess(hi-lo,F(1,10**7))
                self.assertEqual(lo,v.certify(a,M,kernel)[0])

    def test_exact_tv(self):
        q=[3,2,1,0]
        for budget in (0,1,3,6):
            for a in ([1,3,-2,-4],[1,2,2,3],[-3,-4,0,7]):
                best=min(sum((x-y)*v for x,y,v in zip(w,q,a))
                         for w in itertools.product(range(7),repeat=4)
                         if sum(w)==6 and sum(abs(x-y) for x,y in zip(w,q))<=2*budget)
                self.assertEqual(best,transfer(q,a,budget))
        g=self.g[0]
        a,b,_,_=g.solve(g.nom)
        shared,split=g.tv(a,M)
        self.assertTrue(split<0<shared<=b)

    def test_compilation(self):
        g=self.g[0]
        a,b,_,_=g.solve(g.box)
        self.assertGreater(b,0)
        for _,tree in g.mixture(a,M):
            for method in ('bp','direct'):
                ok,record,ns=compile_tree(g.p,tree,method)
                self.assertTrue(ok and record['restored'] and ns>=0)
                self.assertLessEqual(record['l2'],5/8)
                self.assertGreaterEqual(record['gap'],2**-15)

    def test_damage_counterexample(self):
        bad=False
        for raw in self.p:
            p=next(orbit(raw,True))
            g=Game(p,retime(p,baseline(p)[0]))
            a,b,_,_=g.solve(g.nom)
            lo,proof=g.certify(a,M,g.box)
            if lo<0:
                self.assertGreater(b,0)
                q=independent(p,g,proof['word'],proof['endpoints'])
                v=evaluate(p,g,g.mixture(a,M),proof['word'],F(proof['tick_loss']),q)
                self.assertEqual(v,lo)
                bad=True
                break
        self.assertTrue(bad)

    def test_receipts_if_present(self):
        if not (HERE/'results.json').is_file():
            self.skipTest('pending confirmation')
        from run import manifest
        def read(name):
            return json.loads((HERE/(name+'.json')).read_text())
        self.assertEqual(read('frozen'),manifest())
        self.assertEqual(read('plans')['environment'],tag(read('frozen')))
        self.assertEqual(read('results')['plan'],tag(read('plans')))
        self.assertEqual(read('results')['witness'],tag(read('examples')))
        self.assertEqual(read('timing')['results'],tag(read('results')))
        for f in HERE.iterdir():
            if f.is_file():
                self.assertLess(f.stat().st_size,100000)


if __name__=='__main__':
    unittest.main()
