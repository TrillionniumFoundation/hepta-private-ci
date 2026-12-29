"""Regression checks for profile identity, state continuity, and per-step composition."""
import copy
import json
import os
from pathlib import Path
import unittest

import verify_wide as v


class WideProfile(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.repo=Path(os.environ.get('HCSN_ROOT','.'))
        cls.jobs=v.source_check(cls.repo,None,None)
        cls.sweep=v.read(v.OUT/'SWEEP_SMALL.json')
        cls.short=(v.OUT/'WIDE_SMALL.log').read_text()

    def test_recompute(self):
        self.assertEqual(v.check(self.repo),v.read(v.OUT/'CHECK.json'))

    def test_visibility(self):
        v.global_bindings(b'def bounded(x):\n    return abs(x)\n')
        with self.assertRaisesRegex(ValueError,'unbound global: validate'):
            v.global_bindings(b'class Probe:\n    def run(self):\n        validate(True, "x")\n')

    def test_wrong_job(self):
        for name in ('LONG_SMALL','WIDE_HALF','WIDE_ONE'):
            with self.subTest(name=name),self.assertRaises(ValueError):
                v.inspect(self.repo,name,self.jobs[name],self.short)

    def test_two_reports(self):
        with self.assertRaises(ValueError):
            v.inspect(self.repo,'WIDE_SMALL',self.jobs['WIDE_SMALL'],self.short+self.short)

    def test_repeated_inputs(self):
        x=v.inputs()
        self.assertTrue(x[3]==x[15]==x[16]==x[31])
        self.assertEqual(len(set(map(tuple,x))),29)
        self.assertTrue(all(len(t)==32 and max(map(abs,t))<=v.Q for t in x))
        self.assertEqual(len(set(r['state'] for r in self.sweep['records'])),32)

    def test_carry_downgrades(self):
        ref=self.sweep
        for key,val in [('generation',1),('index',2),('weights',ref['records'][0]['weights']),
                        ('prediction_q24',[0]*8),('heads',ref['records'][0]['heads']),
                        ('before',ref['records'][0]['before']),('state','0'*64)]:
            x=copy.deepcopy(ref)
            x['records'][16][key]=val
            with self.subTest(key=key),self.assertRaises(ValueError):
                v.expected('SMALL',x)

    def test_output_commitment(self):
        before=v.expected('SMALL',self.sweep)
        x=copy.deepcopy(self.sweep)
        x['records'][19]['scores_q24'][22]+=1
        after=v.expected('SMALL',x)
        self.assertEqual([i for i,(a,b) in enumerate(zip(before,after)) if a!=b],[19])

    def test_frozen_attribution(self):
        attr=v.read(v.OUT/'ATTR_SMALL.json')
        x=v.attribution_check(attr,self.sweep)
        self.assertEqual(x['boundary_total_q24'],
                         x['boundary_state_under_parent_q24']+x['boundary_edit_at_same_hidden_q24'])
        attr['pred_first_q24'][16][1]+=1
        with self.assertRaises(ValueError):
            v.attribution_check(attr,self.sweep)

    def test_exact_integer_correction(self):
        data=v.read(v.OUT/'READ_SMALL.json')
        attr=v.read(v.OUT/'ATTR_SMALL.json')
        r=v.arithmetic(data,self.sweep,attr)
        self.assertEqual(r['exact_from_accumulator'],32)
        self.assertGreater(r['lost_remainder_mismatches'],0)
        for change in ['ternary','numerator']:
            wrong=copy.deepcopy(data)
            if change=='ternary':
                wrong['ternary'][0]*=-1
            else:
                wrong['numerators'][1][1]+=1
            with self.subTest(change=change),self.assertRaises(ValueError):
                v.arithmetic(wrong,self.sweep,attr)

    def test_native_projection(self):
        original=v.read(v.OUT/'NATIVE.json')
        self.assertEqual(v.native_check(original)['matched_scores'],96)
        original['observed']['ONE']['native_result_sha256']='0'*64
        with self.assertRaises(ValueError):
            v.native_check(original)

    def test_fifteen_physical_rows(self):
        native=v.read(v.OUT/'NATIVE.json')
        details=v.inspect_rows(self.repo,native)
        self.assertEqual(sum(x['projected_coefficients'] for x in details.values()),28175)
        for label,r in details.items():
            self.assertEqual([a['successes'] for a in r['checked']],list(range(5)))
            self.assertEqual([a['bias_q24'] for a in r['checked']],[5592406,6990506,8388608,9786709,11184811])

    def test_long_output_integrity(self):
        raw=(v.OUT/'LONG_SMALL.log').read_text()
        x=json.loads(raw.split('RESULT ')[1])['diagnostics']['observed']
        self.assertEqual(v.long_check('SMALL',x)['matched_events'],32)
        x['events'][16]='0'*64
        self.assertEqual(v.long_check('SMALL',x)['differing_events'],[17])
        x['journal_witness'][0]=x['journal_witness'][1]
        with self.assertRaises(ValueError):
            v.long_check('SMALL',x)

    def test_timing_and_memory(self):
        with self.assertRaises(ValueError):
            v.costs([2],[1],[10],[11],1,'1B')
        with self.assertRaises(ValueError):
            v.costs([1,1],[1,1],[9,9],[10,9],2,'1B')


if __name__=='__main__':
    unittest.main()
