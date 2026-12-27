"""Functional, physical-enclosure and archived-certificate regression tests."""
from core import (np,g,BASE,F,BALLOT,WIDTH,TEST,TEST_SEED,FIT,FIT_SEED,S,HERE,KEY,
                  worlds,build,plan,edit,targets,flip,generation,directed,schedule,
                  coefficients,physical_witness,quotient,json,distinct,LAWS,paths)
from optimize import constraints,margin,smooth
from subsets import load,expose_all,threshold
from verify import read
from alternatives import laws
from holdout import inspect
from benchmark import strict_order
import unittest


class Physical(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lib=cls.enterClassContext(load())
        cls.sig=generation((10,99))
        cls.panel=worlds(FIT_SEED,FIT,1.)[:48]
        cls.rows,cls.trees=build(cls.lib,cls.panel,cls.sig,{})
        g.eval_init()

    def test_sign_and_likelihood(self):
        distinct_histories=set()
        for r in self.rows:
            if r.original<4 or not r.weight:
                continue
            p=self.panel[r.world]
            state=json.loads(r.key)
            distinct_histories.add(len(state['history']))
            seen={s['observation_tick']:s['observation'] for s in state['history']}
            for law,obj in zip(LAWS,(g.OWN,g.NOMINAL),strict=True):
                oracle=g.CTX.Oracle(p,obj,BASE['confusion'])
                prior=g.CTX.deploy['prior_mass'](31,p['prior_distance'])
                for j,transition in enumerate(oracle.transitions):
                    prior=prior@transition
                    if j+1 in seen:
                        prior*=oracle.emissions[j][:,seen[j+1]]
                likelihood=prior.sum()
                value=(2*oracle.posterior(state)-1)*likelihood
                for b in (10,99):
                    vals=r.evidence[law,b]/S
                    for (a,z),x in zip(vals,(value,likelihood),strict=True):
                        self.assertLessEqual(a,x+2e-13)
                        self.assertGreaterEqual(z,x-2e-13)
                self.assertGreater(likelihood,0)
        self.assertGreater(max(distinct_histories),0)

    def test_hidden_and_masks(self):
        block=self.rows[:20]
        facts=expose_all(self.lib,self.panel,block)
        for r,item in zip(block,facts,strict=True):
            if item is None:
                continue
            h,(l,u),_=item
            self.assertTrue(np.all(h[:,0]/S<=r.h+1e-12))
            self.assertTrue(np.all(h[:,1]/S>=r.h-1e-12))
            self.assertLessEqual(l/S,r.bound+1e-12)
            self.assertGreaterEqual(u/S,r.bound-1e-12)
        A,b=constraints(self.rows,[])
        self.assertGreater(margin(np.zeros(49),A,b),0)
        ids=targets(self.rows)
        self.assertTrue(ids)
        changed=flip(self.trees,self.rows,ids)
        for before,after in zip(self.trees,changed,strict=True):
            self.assertEqual(before.keys(),after.keys())
            self.assertTrue(all(after[k]==a or {after[k],a}=={4,5} for k,a in before.items()))
        self.assertTrue(inspect(self.rows,self.trees,changed,True)['approved'])
        self.assertFalse(inspect(self.rows,self.trees,self.trees,True)['approved'])

    def test_derivative(self):
        A,b=constraints(self.rows,targets(self.rows))
        x=np.zeros(49)
        rng=np.random.default_rng(749237)
        direction=rng.normal(size=x.size)
        direction/=np.linalg.norm(direction)
        f=lambda y:smooth(y,A,b,128)
        h=1e-6
        fd=(f(x+h*direction)[0]-f(x-h*direction)[0])/(2*h)
        self.assertAlmostEqual(fd,f(x)[1]@direction,places=8)

    def test_counterexamples_physical(self):
        for origin,x in laws():
            self.assertTrue(physical_witness(x))
        d=read('alternatives')
        for r in d['results'].values():
            self.assertEqual(r['unresolved'],0)
            self.assertEqual(r['positive'],sum(a['opposed'] for a in r['witnesses']))

    def test_tensor_guard(self):
        for bad in (np.zeros(48),np.full(49,np.nan)):
            with self.assertRaises(ValueError):
                edit(bad)
        with self.assertRaises(AssertionError):
            edit(np.ones(49))
        actor,status=edit(np.zeros(49))
        self.assertEqual(status['words'],0)
        self.assertTrue(status['restored'])
        self.assertEqual(plan(self.panel[0],actor),self.trees[0])

    def test_dominance(self):
        old={'payoff':{F(-1):F(3,4),F(1):F(1,4)},'calls':1}
        new={'payoff':{F(-1):F(1,4),F(1):F(3,4)},'calls':1}
        self.assertTrue(strict_order(old,new)['FOSD'])
        self.assertFalse(strict_order(new,old)['FOSD'])
        self.assertEqual(strict_order(old,new)['delta'],1)


class Reports(unittest.TestCase):
    def test_frozen_and_live(self):
        calibration=read('benchmark')
        frozen=read('holdout')
        self.assertFalse(distinct(worlds(FIT_SEED,FIT,1.))&distinct(worlds(TEST_SEED,TEST,1.)))
        for level,record in calibration['panels'].items():
            scores=record['score']['laws']
            for name in ('direct','gradient','shared_direct','shared_gradient'):
                for law in LAWS:
                    result=scores[law][name]
                    self.assertEqual(result['FOSD_fail'],0)
                    self.assertGreater(result['delta']['J'],0)
                    self.assertEqual(result['delta']['calls'],0)
            for label,gate in frozen['panels'][level]['transfer'].items():
                self.assertFalse(gate['approved'])
                for law in LAWS:
                    gated=frozen['panels'][level]['score']['laws'][law][label+'_gate']
                    self.assertEqual(gated['delta']['J'],0)
            for law in LAWS:
                live=frozen['panels'][level]['score']['laws'][law]['robust']
                self.assertGreater(live['delta']['J'],0)
                self.assertEqual(live['FOSD_fail'],0)

    def test_subsets(self):
        cases=read('subsets')['results']
        self.assertFalse(cases['1.0']['results']['2']['box']['proved'])
        self.assertTrue(cases['1.0']['results']['3']['box']['proved'])
        self.assertTrue(cases['1.0']['results']['7']['ball']['proved'])
        self.assertEqual(cases['0.5']['best']['ball']['worst'],'3')

    def test_resolution_thresholds(self):
        earlier=read('resolution')
        focused=read('focus')['panels']
        for key,threshold,count in [('normal',7,3),('half',13,5),('seen',10,12)]:
            record=focused[key]
            self.assertFalse(record['unknown'])
            self.assertEqual(record['bits'],threshold)
            self.assertEqual(record['votes'],count)
            for patch in record['details']:
                self.assertTrue(patch['proved'])
                self.assertEqual(patch['checked'],patch['leaves']*2-1)
                self.assertGreater(patch['minimum'],0)
            if threshold>7:
                self.assertTrue(any(z['status']=='opposed'
                   for by_law in earlier['detailed'][str(threshold-1)].values()
                   for label,z in by_law.items() if label.startswith(key+'_')))
            else:
                self.assertTrue(any(record['one_less'].values()))

    def test_both_constructors(self):
        tasks=read('construct')['tasks']
        for task in tasks:
            self.assertLessEqual(task['gradient_iterations'],256)
            self.assertLessEqual(task['simplex_history']['pivots'],4096)
            x,y=task['outcomes'].values()
            self.assertTrue(x['proved'] and y['proved'])
            self.assertEqual(x['plans'],y['plans'])

    def test_full_cover(self):
        report=read('complete')
        for kind,row in report['search'].items():
            self.assertEqual(sum(r['count'] for r in row['history']),4096)
            for key in ('best_pair','best_bound'):
                self.assertIn(row[key],row['front'])
                opt=report['objectives'][str(row[key])]
                self.assertGreater(opt['continuous_lower'],0)
                self.assertGreaterEqual(opt['worst'],opt['continuous_lower'])
        for task in report['winners']:
            self.assertTrue(task['gradient']['proved'])
            if task['direct']['proved']:
                self.assertEqual(task['direct']['plans'],task['gradient']['plans'])

    def test_single_flips_float_oracles(self):
        # Check the ordering argument in the binary64-oracle task as well as in the
        # real-valued model. A marginal switch is independent of all other switches
        # because no earlier decision changes and each path ends at just one label.
        from core import score
        g.eval_init()
        panel=worlds(TEST_SEED,TEST,1.)
        chosen=set(read('complete')['targets'])
        offset=checks=0
        for p in panel:
            tree=plan(p,g.BASE)
            for j,key in enumerate(tree,offset):
                if j not in chosen:
                    continue
                moved=dict(tree)
                self.assertIn(tree[key],(4,5))
                moved[key]=9-tree[key]
                scores=score(p,dict(clean=tree,flip=moved))
                for law in LAWS:
                    old,new=[scores[law,k] for k in ('clean','flip')]
                    self.assertEqual(old['calls'],new['calls'])
                    change=strict_order(old,new)
                    self.assertTrue(change['FOSD'])
                    self.assertGreater(change['delta'],0)
                    checks+=1
            offset+=len(tree)
        self.assertEqual(checks,len(chosen)*2)
        self.assertEqual(offset,3134)

    def test_release_inputs(self):
        from core import direct_observe,quantized
        from release import CODES,cells
        raw=[BASE['core']['raw'],g.codec.decode(g.E6)['nominal_raw']]
        for bits in (9,10):
            refs=tuple(tuple(i>>(10-bits) for i in row) for row in CODES)
            expected=[quantized(direct_observe(quotient(x)),bits) for x in raw]
            self.assertTrue(np.array_equal(cells(bits,refs),expected))
        bad=(True,*CODES[0][1:])
        for codes in (CODES[:1],(CODES[0][1:],CODES[1]),(bad,CODES[1])):
            with self.assertRaises(ValueError):
                cells(10,codes)

    def test_release_decisions(self):
        report=read('release')
        complete=read('complete')
        result=report['items']
        self.assertEqual(report['baseline']['nodes'],3134)
        for key in ('direct','gradient'):
            item=result[key]
            self.assertTrue(item['accepted'])
            self.assertTrue(item['readback']['restored'])
            self.assertEqual(item['actions']['nodes'],3134)
            self.assertGreater(item['actions']['gap_units'],0)
            self.assertEqual(item['rows'],complete['winners'][0]['ids'])
            self.assertEqual(item['plans'],complete['winners'][0][key]['plans'])
            self.assertEqual(item['lower'],complete['objectives']['2714']['continuous_lower'])
            self.assertGreater(F(*item['lower_exact']),0)
        for key in ('missing','shape','over','zero','transfer','coarse'):
            self.assertFalse(result[key]['accepted'])
        self.assertEqual(result['transfer']['reason'],'chronology')
        self.assertEqual(result['coarse']['reason'],'opposed')
        self.assertLess(result['coarse']['examples']['738']['upper'],0)

    def test_extra_reads(self):
        from increment import regions
        from ranges import contains,direct_observe
        info=read('increment')
        self.assertEqual(info['minimum_additional'],2)
        self.assertEqual(info['added_mask'].bit_count(),2)
        self.assertGreater(info['lower'],0)
        for law in LAWS:
            for record in info['positive'][law].values():
                self.assertTrue(record['proved'])
                self.assertGreater(record['minimum'],0)
                self.assertEqual(record['nodes'],2*record['leaves']-1)
        seen=set()
        for key,record in info['negative'].items():
            x=record['physical']
            self.assertTrue(physical_witness(x))
            self.assertLess(record['upper'],0)
            refs=direct_observe(x)
            self.assertFalse(contains(regions(info['added_mask'])[1],refs))
            for mask in range(128):
                if mask&int(key)==mask:
                    self.assertTrue(contains(regions(mask)[1],refs))
                    seen.add(mask)
        self.assertTrue(all(i in seen for i in range(128) if i.bit_count()<2))

    def test_lower_precision_projection(self):
        fine=read('complete')
        coarse=read('coarse')
        self.assertEqual(coarse['targets'],fine['targets'])
        self.assertEqual(coarse['allowed'].bit_count(),10)
        for kind,report in coarse['summary'].items():
            sup=fine['search'][kind]['front']
            projected={m&coarse['allowed'] for m in sup}
            expected={m for m in projected if not any(m!=q and m&q==m for q in projected)}
            self.assertEqual(set(report['projected_maxima']),expected)
            self.assertEqual(report['projected_tasks'],sum(x['removed'] for x in report['history']))
            self.assertTrue(all(m&coarse['allowed']==m for m in report['front']))
            for field in ('best_bound','best_pair'):
                self.assertIn(report[field],report['front'])
                self.assertGreater(coarse['objectives'][str(report[field])]['continuous_lower'],0)
        for winner in coarse['construct']:
            if winner['direct']['proved'] and winner['gradient']['proved']:
                self.assertEqual(winner['direct']['plans'],winner['gradient']['plans'])

    def test_mask_coverage(self):
        report=read('frontier')
        for region,record in report['searches'].items():
            left=set(range(1<<len(report['targets'])))
            for step in record['history']:
                m=step['mask']
                if step['proved']:
                    dead={k for k in left if k&m==k}
                else:
                    dead={k for k in left if k&step['active']==step['values']}
                self.assertEqual(len(dead),step['count'])
                self.assertIn(m,dead)
                left-=dead
            self.assertFalse(left)
            for key in ('best_point_pair','best_certificate'):
                self.assertIn(record[key],record['front'])
                self.assertGreater(report['objectives'][str(record[key])]['continuous_lower'],0)


if __name__=='__main__':
    unittest.main()
