"""Conformance checks for this finite E6 proof. Run with python3 -B and assertions."""
from ranges import (np, HERE, digest, C, UNIT, S, F, CUT, direct_observe, contains,
                    box, frequency_cells, quantized, physical_witness, poisson_weights)
from bench import BASE, g, reference_six, landing, tables, quotient
from study import population, plan, solve, actor, N, action, DRAFT
from tight import compiled, Sharper, winner
from support import support
from risk import power_lower, affinity_lower, bounds
from counts import cells_from_counts, DESIGN
from narrow import candidates, QUERIES, decode
from phase import extra, complete
from single import regions, permitted, stripped, replay
from decimal import Decimal as D, localcontext
import json
import unittest


def read(part):
    return json.loads((HERE/(part+'.json')).read_bytes())


class Envelope(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.truth=quotient(BASE['core']['raw'])
        cls.y=direct_observe(cls.truth)
        cls.cell=quantized(cls.y,12)
        cls.outer=box(cls.cell)
        cls.mid=solve(cls.cell.mean(1))
        cls.candidate=actor(cls.mid)
        cls.lib=cls.enterClassContext(compiled(trap=True))
        cls.cert=Sharper(cls.lib,cls.outer,cls.candidate)
        cls.worlds=population(N)

    def assertCovered(self,interval,x,tolerance=1e-12):
        self.assertTrue(np.all(interval[...,0]/S<=x+tolerance))
        self.assertTrue(np.all(interval[...,1]/S>=x-tolerance))

    def test_absorbing_generator(self):
        observed=np.r_[reference_six(BASE),landing(BASE,CUT)]
        enclosure=np.array([z.mid()/UNIT for z in self.y])
        np.testing.assert_allclose(observed,enclosure,rtol=0,atol=1e-13)
        self.assertTrue(all(v.hi-v.lo<UNIT>>140 for v in self.y))
        self.assertTrue(physical_witness(self.truth))
        self.assertFalse(physical_witness([*self.truth[:-1],.2]))

    def test_nesting_and_counts(self):
        parent=quantized(self.y,8)
        for b in range(9,33):
            cell=quantized(self.y,b)
            self.assertTrue(np.all(parent[:,0]<=cell[:,0]) and np.all(cell[:,1]<=parent[:,1]))
            self.assertTrue(contains(cell,self.y))
            parent=cell
        for exponent,events,cell in frequency_cells(self.y):
            self.assertTrue(contains(cell,self.y))
            np.testing.assert_array_equal(cell.mean(1),np.array(events)/2**exponent)
            self.assertEqual(events,read('study')['cells']['n'+str(exponent)]['counts'])

    def test_invalid(self):
        for bad in (np.zeros((7,2)),np.full((7,2),np.nan),self.cell[:-1],self.cell[:,::-1]):
            with self.assertRaises(ValueError):
                box(bad)
        self.assertFalse(contains(self.cell,direct_observe([*self.truth[:3],1.4,*self.truth[4:]])))

    def test_interior_reconstructions(self):
        rng=np.random.default_rng(7806813)
        self.assertCovered(self.cert.tables,tables(BASE))
        for x in [self.truth,self.mid]+[
                solve(self.cell[:,0]+(self.cell[:,1]-self.cell[:,0])*r)
                for r in rng.uniform(.01,.99,(5,7))]:
            self.assertTrue(contains(self.cell,direct_observe(x)))
            self.assertTrue(physical_witness(x))
            self.assertTrue(np.all(self.outer[:,0]<=x) and np.all(x<=self.outer[:,1]))
            self.assertCovered(self.cert.tables,tables(actor(x).artifact))

    def test_poisson(self):
        weights=poisson_weights()
        with localcontext() as ctx:
            ctx.prec=90
            for j,mu in enumerate((32,64,96,192)):
                v=D(-mu).exp()
                for i,(lo,hi) in enumerate(weights[:,j]):
                    self.assertLessEqual(int(lo),v*S)
                    self.assertLessEqual(v*S,int(hi))
                    v=v*mu/(i+1)
                self.assertLess(2*v*S,1)

    def test_tanh(self):
        grid=np.r_[-100.,-20.,-19.9999,-1e-15,0.,1e-15,19.9999,20.,100.,
                   np.linspace(-20.,20.,401)]
        data=np.column_stack([np.rint(grid*S)]*2).astype('i8')
        result=np.empty_like(data)
        self.lib.enclose_tanh(data,result,len(data))
        with localcontext() as ctx:
            ctx.prec=90
            for (v,_),(lo,hi) in zip(data,result,strict=True):
                e=(D(-2*int(v))/S).exp()
                exact=S*(1-e)/(1+e)
                self.assertLessEqual(int(lo),exact)
                self.assertLessEqual(exact,int(hi))

    def test_public_histories(self):
        histories=set()
        for i in (4,61,62,88,114):
            p=self.worlds[i]
            tree=plan(p,self.candidate)
            states=[json.loads(k) for k in tree]
            for s in (states[0],max(states,key=lambda s:len(s['history'])),states[-1]):
                histories.add(len(s['history']))
                intervals=(self.cert.enclose(p,s),self.cert.improve(p,s,False),
                           self.cert.improve(p,s,True))
                for model in (g.BASE,self.candidate):
                    q=np.asarray(model.predict(p,s)['q'])
                    for scores in intervals:
                        self.assertCovered(scores,q)
        self.assertGreater(max(histories),0)

    def test_action_priority(self):
        legal=[True,True,True,False]
        scores=np.array([[1,1],[1,1],[0,1],[5,6]])
        self.assertEqual(winner(scores,legal),0)
        scores[0]=[0,1]
        self.assertIsNone(winner(scores,legal))
        scores[1]=[2,3]
        self.assertEqual(winner(scores,legal),1)
        self.assertIsNone(winner(None,legal))

    def test_count_decoder(self):
        for e,scope in QUERIES:
            row=read('narrow')['results'][scope]
            self.assertGreater(row['min_gap_units_2m48'],row['twice_radius_units_2m48'])
            n=1<<e
            mean=np.array([v.mid()/UNIT for v in self.y])
            for sign in (1,-1,np.array([1,-1,1,-1,-1,1,1])):
                counts=np.rint(mean*n+sign*((2<<(e//2))-1)).astype('i8').tolist()
                options=dict(candidates(counts,e))
                self.assertLessEqual(len(options),128)
                self.assertIn(tuple(row['center_codes']),options)
                if scope=='full':
                    also=dict(extra(counts))
                    self.assertLessEqual(len(also),128)
                    self.assertIn(tuple(read('phase')['centers']),also)
                    self.assertTrue(all(contains(c,self.y) for c in also.values()))
                self.assertTrue(all(contains(c,self.y) for c in options.values()))
            self.assertEqual(list(candidates([0]*7,e)),[])
            with self.assertRaises(ValueError):
                list(candidates([n+1]*7,e))
        for bits,e,scope in DESIGN:
            row=read('counts')['results'][scope]
            n=1<<e
            counts=[round(n*v.mid()/UNIT) for v in self.y]
            grid=dict(cells_from_counts(counts,bits,e))
            self.assertLessEqual(len(grid),128)
            self.assertIn(tuple(row['centers_half_steps']),grid)
        p=self.worlds[0]
        self.assertEqual(decode(self.lib,[0]*7,(30,'root'),[p]),[None])
        self.assertEqual(complete(self.lib,[0]*7,[p]),[None])
        sample=[round((1<<30)*v.mid()/UNIT) for v in self.y]
        key=g.context.canonical(g.CTX.initial(p))
        self.assertEqual(decode(self.lib,sample,(30,'root'),[p]),[{key:plan(p,g.BASE)[key]}])

    def test_one_checkpoint(self):
        report=read('single')
        self.assertFalse(report['persisted'])
        a,b,joined,missing=regions()
        self.assertEqual(missing,[104])
        counts=read('study')['cells']['n32']['counts']
        c=permitted(counts,joined)
        self.assertIsNotNone(c)
        self.assertIsNone(permitted(counts[:-1],joined))
        self.assertIsNone(permitted([0]*7,joined))
        template=stripped(BASE)
        self.assertEqual(set(template['core']),{'kind','optimizer_constraint'})
        m,x=replay(template,solve(c.mean(1)))
        for region in (a,b,c,joined):
            self.assertTrue(contains(region,direct_observe(x)))
        self.assertEqual(m.artifact['network'],BASE['network'])
        for name,row in report['results'].items():
            if name=='fault':
                self.assertFalse(row['approved'])
            else:
                self.assertTrue(row['approved'] and row['inside_sample_interval'])
                self.assertEqual(row['plan'],report['checked_plan'])
                self.assertEqual(row['checked'],890)

    def test_fault_roots(self):
        bad=actor(DRAFT)
        changes=sum(action(p,g.CTX.initial(p),g.BASE)!=action(p,g.CTX.initial(p),bad)
                    for p in self.worlds)
        self.assertEqual(changes,55)
        self.assertGreater(np.min(BASE['confusion']),0)

    def test_reachability(self):
        total=positive=0
        for p in self.worlds:
            self.assertTrue(0<=p['failure_probability']<1)
            tree=plan(p,g.BASE)
            reachable=support(p,tree)
            self.assertLessEqual(reachable.items(),tree.items())
            total+=len(tree)
            positive+=len(reachable)
        self.assertEqual(total,read('study')['checked_clean'])
        self.assertEqual(positive,read('support')['upper']['parent_nodes'])
        self.assertLess(positive,total)


class Evidence(unittest.TestCase):
    def test_affinity_and_rounding(self):
        x=(C(.5),C(.5))
        y=(C(.25),C(.5))
        r=affinity_lower(x,y)
        self.assertEqual(affinity_lower(x,x),UNIT)
        with localcontext() as ctx:
            ctx.prec=95
            exact=(D(1)/8).sqrt()+(D(3)/8).sqrt()
            self.assertLessEqual(D(r)/UNIT,exact)
            self.assertLess(exact-D(r)/UNIT,D('1e-68'))
        for n in (0,1,2,3,10,43):
            self.assertLessEqual(F(power_lower(r,n),UNIT),F(r,UNIT)**n)
        self.assertEqual(bounds(r)['minimum_n_for_5pct'],24)

    def test_sources(self):
        for name in ('study','witness','tight','minimum','consequences','risk','support','close','counts','narrow','phase','single'):
            record=read(name)
            self.assertEqual(record['e6'],read('study')['e6'])
            for k,v in record['source'].items():
                self.assertEqual(digest(HERE/k),v,(name,k))

    def test_comparators(self):
        study=read('study')
        self.assertEqual(study['worlds'],128)
        self.assertEqual(len(study['cells']),18)
        self.assertFalse(study['smoke'] or study['adopted'])
        for name,r in study['cells'].items():
            self.assertEqual(study['aliases'][name+'_direct'],study['aliases'][name+'_gradient'])
            self.assertTrue(r['covered'])
            self.assertEqual(r['bad_root']+r['bad_accept'],0)
            self.assertLess(r['between'],1e-13)
        for row in read('risk')['illustrative'].values():
            for arm in row.values():
                self.assertEqual(arm['disagree'],0)

    def test_identification(self):
        for n,row in read('tight')['results'].items():
            w=read('witness')['results'].get(n,{})
            for scope in ('root','full'):
                self.assertFalse(int(w.get(scope+'_bits','0'),16)&int(row[scope+'_bits'],16))
        for row in read('minimum')['results'].values():
            self.assertEqual(int(row['bits'],16),(1<<128)-1)
        cases=read('consequences')['counterexamples']
        low=read('support')['lower']
        for law in g.ex.LAWS:
            self.assertEqual(cases['b10'][law]['prefix'],1)
            self.assertGreater(low[law]['prefix'],0)
            self.assertEqual(cases['b12'][law]['prefix'],0)
        for row in (cases['b10'],low,cases['b12']):
            self.assertNotEqual(row['alternative'],row['clean'])
        self.assertEqual(read('close')['verified'],128)
        self.assertEqual(read('counts')['results']['full']['verified'],128)
        self.assertEqual(read('narrow')['results']['root']['verified'],128)
        self.assertEqual(read('narrow')['results']['support']['verified'],128)
        row=read('phase')
        self.assertEqual(row['verified'],128)
        self.assertEqual(row['subset_ids'],[104])
        self.assertGreater(row['min_gap_units_2m48'],row['twice_radius_units_2m48'])


if __name__=='__main__':
    unittest.main()
