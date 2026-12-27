"""Closed-loop, offline identification, numerical and information-flow tests."""
import ast
import copy
from itertools import product
import json
import math
from pathlib import Path
import unittest

import numpy as np

import editor as ed
import run
import sim
import witness
import paper

HERE=Path(__file__).resolve().parent

class Editor(unittest.TestCase):
    def test_no_scorer_interface(self):
        data=json.loads(run.anonymous_packet(run.DEV,1,3))
        self.assertEqual(set(data),{'policy','source','target'})
        raw=sim.pack(data)
        for word in ('nominal_raw','seed','sha256','packets','"id"','"label"','"law"','"shift"',
                     '"timestamp"','"target_tick"','"state"','"posterior"'):
            self.assertNotIn(word.encode(),raw)
        a=run.worker(raw)
        self.assertEqual(a,run.worker(raw))
        bad=dict(data,law=1)
        self.assertRaises(ValueError,ed.plan,bad)
        with self.assertRaises(ValueError):
            ed.unpack(dict(data['target'][0],seed=1))
        tree=ast.parse((HERE/'editor.py').read_text())
        imports={x.name for node in ast.walk(tree) if isinstance(node,ast.Import) for x in node.names}
        self.assertEqual(imports,{'numpy','math','json','sys'})
        self.assertFalse(any(isinstance(x,ast.ImportFrom) for x in ast.walk(tree)))
        self.assertFalse(any(isinstance(x,ast.Name) and x.id in ('open','eval','exec','__import__')
                             for x in ast.walk(tree)))

    def test_replay_matches_policy(self):
        replay=ed.Replay(sim.VISIBLE)
        seen=set()
        for ep in sim.episodes(run.DEV,3,7,1,70):
            w,_,y,shift=ep
            row,state=sim.play(ep,sim.BASE)
            seen.update(row['events'])
            for s in (0,1):
                _,p,h,k=replay.trace(row,s)
                truth=sim.BASE.predict(w,sim.translate_state(state,s))
                self.assertAlmostEqual(h@replay.w,truth['logit'],places=12)
                self.assertAlmostEqual(p,truth['bank'][7],places=13)
                self.assertEqual(k,None if row['success'] is None else y^(shift%2))
        self.assertTrue({-1,0,1,None}<=seen)

    def test_normalized_adaptive_likelihood(self):
        replay=ed.Replay(sim.VISIBLE)
        def all_traces(w):
            total=np.zeros(4)
            leaf=[0]
            def traverse(st,path,events,mass):
                a,_=sim.predict(sim.BASE,w,st)
                if a in sim.END:
                    for success in ((None,) if a==0 else (0,1)):
                        gross=0 if success is None else 2*success-1
                        rec={'calendar':{k:w[k] for k in sim.DOCS},'success':success,
                             'return':gross-st['charges'],'actions':path+[a],'events':events}
                        total[:]+=np.exp(ed.score(replay.features([rec])))*mass
                        leaf[0]+=1
                    return
                due=sim.CTX.due_request(w,st,a)
                f=w['failure_probability']
                kids=[(None,1.)] if due is None else [(-1,f),(0,1-f),(1,1-f)]
                for bit,prob in kids:
                    if prob:
                        ns=sim.CTX.successor(w,st,a,sim.event(due,bit))
                        traverse(ns,path+[a],events+[bit],mass*prob)
            traverse(sim.CTX.initial(w),[],[],1.)
            self.assertTrue(np.allclose(total,1,atol=1.e-12,rtol=0))
            return leaf[0]
        n=sum(all_traces(dict(ep[0],failure_probability=.25))
              for ep in sim.episodes(run.DEV,2,3,1,12))
        self.assertGreater(n,24)

    def test_malformed(self):
        row=run.logs(run.DEV,1,2,0,1)[0]
        self.assertRaises(ValueError,ed.unpack,dict(row,events=[0]*9))
        self.assertRaises(ValueError,ed.unpack,dict(row,success=2))
        self.assertRaises(ValueError,ed.unpack,dict(row,**{'return':99}))
        self.assertRaises(ValueError,ed.unpack,dict(row,actions=[3,4],events=[None]))
        self.assertRaises(ValueError,ed.unpack,dict(row,actions=[1,4],events=[1]))
        self.assertRaises(ValueError,ed.Replay,dict(sim.VISIBLE,seed=234))

    def test_thresholds(self):
        self.assertEqual(ed.choose(np.array([.01,.81,.11,.07]),True,.8),1)
        self.assertEqual(ed.choose(np.array([.01,.81,.11,.07]),False,.8),0)
        self.assertEqual(ed.choose(np.array([.01,.79,.11,.09]),True,.8),0)
        self.assertEqual(ed.choose(np.array([0.,.49,.51,0.]),True,60/61),0)

class Solver(unittest.TestCase):
    def test_backward_pass(self):
        rng=np.random.default_rng(824)
        x=rng.normal(size=(20,49))
        y=rng.integers(0,2,size=20)
        w=rng.normal(size=49)
        a=rng.normal(size=49)
        f=lambda v:ed.logistic(x,y,v,a,ed.RIDGE)
        loss,g=f(w)
        for i in range(49):
            u=np.eye(49)[i]*1.e-5
            self.assertAlmostEqual((f(w+u)[0]-f(w-u)[0])/2.e-5,g[i],places=8)
        v,residual,fit=ed.bp(x,y,a,a,.125)
        self.assertLess(residual,1.e-9)
        self.assertLess(fit,f(a)[0])
        self.assertLessEqual(np.linalg.norm(v-a),.125+1.e-13)
        self.assertTrue(np.array_equal(ed.bp(x[:0],y[:0],a,a,.5)[0],a))

    def test_polarity(self):
        rng=np.random.default_rng(981)
        for _ in range(30):
            x=rng.normal(size=(20,1))
            y=rng.integers(0,2,size=20)
            v,g,_=ed.bp(x,y,np.ones(1),np.zeros(1),1.,0.)
            self.assertEqual(v[0]<0,((2*y-1)@x)[0]<0)
            self.assertLessEqual(abs(v[0]),1.)
            self.assertLess(g,1.e-9)

    def test_patch_boundaries(self):
        original,r0=sim.patch(ed.wire(0))
        self.assertEqual(r0['before'],r0['after'])
        actor,r=sim.patch(ed.wire(3))
        self.assertLessEqual(r['network']+r['table'],101)
        self.assertEqual(r['table'],4)
        self.assertRaises(ValueError,sim.restore,sim.CLEAN,sim.CLEAN,r)
        self.assertRaises(ValueError,sim.patch,dict(ed.wire(0),extra=5))
        self.assertRaises(ValueError,sim.patch,dict(ed.wire(0),last=3))
        self.assertRaises(ValueError,sim.patch,dict(ed.wire(0),vector=[float('nan')]*49))
        self.assertRaises(ValueError,sim.patch,dict(ed.wire(0),vector=[11.]*49))
        for k in ('b2','w2'):
            self.assertTrue(np.array_equal(actor.network[k][:3],original.network[k][:3]))

    def test_exact_wire_recovery(self):
        for code in range(4):
            actor,rec=sim.patch(ed.wire(code))
            for j in (0,4):
                for ep in sim.episodes(run.DEV,4,code+j,1,16):
                    expected=sim.play(ep,sim.BASE,clean=True)[0]
                    adapter=sim.play(ep,sim.BASE,adapter=code)[0]
                    observed=sim.play(ep,actor)[0]
                    self.assertTrue(run.same_execution(observed,adapter))
                    self.assertTrue(run.clean_equivalence(observed,expected,code))

    def test_first_passage_is_not_reset_occupancy(self):
        from scipy.linalg import expm
        maximum=0.
        for (dt,d),A in sim.BASE.tables.items():
            g=np.array(sim.ORIGINAL['core']['generators'][str(d)])
            self.assertLess(np.max(abs(expm(dt*g)-A)),1.e-11)
            g[31:]=0
            h=expm(dt*g)[:31,31:].sum(1)-A[:31,31:].sum(1)
            self.assertGreaterEqual(float(h.min()),-1.e-11)
            maximum=max(maximum,float(h.max()))
        self.assertGreater(maximum,.5)

class Identification(unittest.TestCase):
    def test_ope_exact(self):
        rng=np.random.default_rng(8179)
        for _ in range(20):
            opts=[{(float(rng.integers(-130,90))/100,int(rng.integers(1,8)))
                   for _ in range(3 if i<4 else 1)} for i in range(20)]
            vals=[sim.metric([[r,n,0,1,0] for r,n in z])[0] for z in product(*opts)]
            self.assertTrue(np.allclose(sim.range20(opts),(min(vals),max(vals)),atol=1.e-13))
        self.assertRaises(ValueError,sim.range20,opts[:19])

    def test_unidentified(self):
        report=witness.fixed_counterexample()
        self.assertEqual(report['depth_checks'],256)
        self.assertGreater(report['minimum_gap'],.28)
        self.assertLess(report['safe_error'][0],.05)
        self.assertGreater(report['safe_error'][1],.05)
        w=witness.public()
        actor,_=witness.probe()
        ep=w,(1,)*6,1,0
        old=sim.play(ep,sim.BASE)[0]
        poss,missing=sim.possibilities(w,old,actor)
        self.assertTrue(missing)
        self.assertEqual(len(poss),2)
        for code in (0,2):
            after=sim.play((*ep[:3],code),actor)[0]
            self.assertIn((after['return'],7),poss)

    def test_paper_readout(self):
        v=paper.compare()
        self.assertEqual(v['per_row_best'],{20:[16,0,0],200:[15,0,1],1000:[9,3,4]})
        self.assertEqual(v['Fable 5.2'][20],[16,0,0])
        self.assertLess(v['Opus 5.5'][20][0],16)
        self.assertEqual(v['Fable 5.1'][20][2],5)

if __name__=='__main__':
    unittest.main()
