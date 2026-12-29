"""Fail closed on mismatched active identities and paired-but-wrong interpretation."""
import copy
import unittest
import numpy as np
from .independent import (HEADS,aggregated,check_report,decisions,digest,evolve,
                          inputs,literals,reference_levels)


def panel():
    return [dict(y=[0,1]*8,t=list(range(16)),run_ids=list(range(i*16,(i+1)*16)),repo=str(i%3))
            for i in range(8)]


class IndependentDevice(unittest.TestCase):
    def test_input(self):
        p = panel()
        x,_,coverage = inputs(p)
        self.assertEqual(coverage['unique_runs'],128)
        self.assertEqual(coverage['legal_count'],[24,0,35,69,0])
        self.assertEqual(coverage['cost_levels'],17)
        self.assertEqual(x.dtype,'<f4')
        for flag in ('repeat','bad value','bad time'):
            q = panel()
            if flag=='repeat':
                q[7]['run_ids'][15] = 0
            elif flag=='bad value':
                q[3]['y'][6] = True
            else:
                q[5]['t'][15] = 2
            with self.assertRaises(ValueError):
                inputs(q)

    def test_hold_precedence(self):
        x,_,_ = inputs(panel())
        mask = x[:,:,12:16]
        output = {'VERIFY':mask-.5,'ACT':np.zeros_like(mask)}
        actions,gaps = decisions(output,x)
        self.assertFalse(actions.any())
        self.assertEqual(gaps.count(None),24)
        self.assertEqual(gaps.count(0.),104)
        output['VERIFY'][2,4,1] *= -1
        with self.assertRaises(ValueError):
            decisions(output,x)

    def test_semantic_counterexample(self):
        x,_,_ = inputs(panel())
        acts = np.zeros((8,16),dtype='u1')
        labels = np.full((733,4),2,dtype='u1')
        vals = {k:np.zeros((8,16,4),'<f4') for k in HEADS}
        vals['codes'] = np.zeros((733,4),'<f4')
        rec = dict(size='test',facts={},inputs=digest(x),changes=[],decisions=acts.size,
                   cpu_actions=digest(acts),gpu_actions=digest(acts),
                   lexical_mismatches=0,cpu_lexical=digest(labels),gpu_lexical=digest(labels),
                   errors={k:dict(n=a.size,peak=0.,mean=0.) for k,a in vals.items()},passed=True)
        self.assertEqual(check_report(rec,'test',{},x,vals,acts,labels),512*7+2932)
        wrong = labels.copy()
        wrong[3,0] = 1
        for kind in ('meaning','shape','nan','labels','decision'):
            t = copy.deepcopy(rec)
            if kind=='meaning':
                t['cpu_lexical'] = t['gpu_lexical'] = digest(wrong)
            elif kind=='shape':
                t['errors']['PRED']['n'] -= 1
            elif kind=='nan':
                t['errors']['PRED']['peak'] = np.nan
            elif kind=='labels':
                t['cpu_lexical'] = digest(wrong)
            else:
                t['cpu_actions'] = t['gpu_actions'] = digest(acts+1)
            with self.assertRaises(ValueError):
                check_report(t,'test',{},x,vals,acts,labels)

    def test_source_literals(self):
        self.assertEqual(literals(b"pins = {'n':1}",['pins']),{'pins':{'n':1}})
        for raw in [b"pins = {}\npins = {}",b"pins = dict()",b"empty = 2"]:
            with self.assertRaises(ValueError):
                literals(raw,['pins'])

    def test_flow(self):
        x = np.linspace(-1.,1.,128,dtype='<f4').reshape(2,16,4)
        y,s = evolve(x,x)
        self.assertEqual(y.dtype,np.float32)
        self.assertEqual(s.shape,(2,2,4))
        self.assertTrue(np.all(s>=0) and np.all(s<=1))
        z = reference_levels()
        self.assertEqual(z[2],0)
        self.assertTrue(np.all(z[1:]>z[:-1]))

    def test_active_binding(self):
        self.assertEqual(aggregated({'a':'0','b':'1'}),aggregated({'b':'1','a':'0'}))
        self.assertNotEqual(aggregated({'a':'0','b':'1'}),aggregated({'b':'0','a':'1'}))
