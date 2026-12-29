"""Local tests on scalar fixtures and the first archived seed; no training."""
from fractions import Fraction as F
from pathlib import Path
import runpy
import unittest
m=runpy.run_path(str(Path(__file__).with_name('verify463.py')))
B=m['BOOKS']
class Checks(unittest.TestCase):
    def test_earliest_step(self):
        h=[[i,k]for i,k in zip(m['STEPS'],[5.,4.,2.,2.,3.])]
        self.assertEqual(m['choose'](h),[200,2.])
        runs=[dict(name=a,milli=b,validation=h)for a,b in m['ORDER']]
        self.assertEqual(m['pick_rates'](runs),[0,1])
    def test_matched_batch_removal(self):
        scores={b:[[F(1)]*64 for _ in range(5)]for b in B}
        for j,d in [(19,2),(37,3),(38,1)]:
            scores[B[0]][1][j]+=d
        drops={b:[]for b in B}
        a=m['analyze'](scores,0,1,drops)
        self.assertEqual(a['equal_book'],F(6,192))
        self.assertEqual(a['equal_target'],a['equal_book'])
        drops[B[0]]=[19,37]
        a=m['analyze'](scores,0,1,drops)
        self.assertEqual(a['equal_book'],F(1,186))
        self.assertEqual(a['equal_target'],F(1,190))
        self.assertEqual(a['retained_targets'],97280)
        drops[B[0]]=range(64)
        b=m['analyze'](scores,0,1,drops)
        self.assertEqual(b['retained_targets'],65536)
        self.assertEqual(b['equal_book'],0)
    def test_three_seeds_do_not_multiply_positions(self):
        rows={}
        for seed in m['SEEDS']:
            a=seed-2931
            scores={b:[[F(3)]*64 for _ in range(5)]for b in B}
            for j,k in enumerate(B):
                scores[k][1]=[F(2+j+a)]*64
            rows[seed]=m['analyze'](scores,0,1,{b:[]for b in B})
        r=m['combine'](rows)
        self.assertEqual(r['unique_targets'],98304)
        self.assertEqual(r['per_seed'],[0,1,2])
        self.assertEqual(r['seed_mean'],1)
        self.assertEqual(r['cell_signs'],dict(positive=6,negative=1,zero=2))
        with self.assertRaises(ValueError):
            m['combine']({2931:rows[2931]})
    def test_first_seed_and_denominators(self):
        result=m['verify']()
        r=result['analyses']['full']['003']['by_seed'][2931]
        self.assertEqual(r['equal_book'],F(295275251,1610612736))
        self.assertEqual(r['batch_signs']['positive'],192)
        self.assertEqual(len(result['controls']),3)
        self.assertEqual(result['editions'][12]['drop_groups'],[19,37])
        if result['complete']:
            self.assertEqual(result['prior_matches']['after_scoring'],36)
            self.assertEqual(result['observed_runs'],12)
        else:
            self.assertNotIn('across_seeds',result['analyses']['full']['003'])
if __name__=='__main__':
    unittest.main()
