"""Descriptive-statistic identities and replay checks. Pure Python, no new measurements."""
import copy
from fractions import Fraction as F
import json
from pathlib import Path
import runpy
import sys
import unittest

HOME=Path(__file__).resolve().parent
tools=runpy.run_path(str(HOME/'analyze.py'))
capture=runpy.run_path(str(HOME/'project.py'))
archive=Path(sys.argv.pop(1)) if len(sys.argv)>1 and not sys.argv[1].startswith('-') else None


class Policy(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.x=json.loads((HOME/'measurements.json').read_text())
        cls.d=tools['run'](archive)
        cls.rows=cls.d['creation']['by_block']

    def test_direct_arithmetic(self):
        # Independent first-row subtraction from the original integer clock.
        self.assertEqual(self.rows['B-A']['paired_ms'][0],49.167044)
        self.assertEqual(self.rows['C-A']['paired_ms'][0],-182.246514)
        self.assertEqual(self.rows['D-C']['paired_ms'][0],19.670440)
        self.assertEqual(self.rows['cross']['paired_ms'][0],-29.496604)

    def test_full_balance(self):
        self.assertEqual(len(self.d['within_block_ordered_pairs']),12)
        self.assertEqual(self.d['extra_across_rows'],['CB','DC','AD'])
        self.assertEqual(self.rows['window']['negative'],4)
        self.assertEqual(self.rows['source']['negative'],2)
        self.assertEqual(self.d['creation']['min_8_minus_max_32_ms'],73.479629)

    def test_leave_one(self):
        self.assertTrue(all(v<0 for v in self.rows['window']['leave_one_mean_ms']))
        for name in ('source','cross','B-A','D-C'):
            values=self.rows[name]['leave_one_mean_ms']
            self.assertLess(min(values),0)
            self.assertGreater(max(values),0)

    def test_factor_convention(self):
        # Algebra only. A joint increase of four units corresponds to two marginal means of two.
        v=tools['fixed'](dict(A=0,B=0,C=0,D=4))
        self.assertEqual([v[k] for k in ('source','window','cross')],[2,2,4])

    def test_order_model(self):
        # Fixed offset by block and position cancels in the complete Latin square.
        x=copy.deepcopy(self.x)
        for item in x['calls']:
            item['elapsed_ns']+=10**6*(2*(item['index']//4)+7*(item['index']%4))
        modified=tools['derive'](x)
        self.assertEqual(modified['creation']['order_sensitivity'],self.d['creation']['order_sensitivity'])

    def test_small_exact_solution(self):
        self.assertEqual(tools['solve']([[1,0],[1,1],[1,2]],[1,3,4]),[F(7,6),F(3,2)])
        with self.assertRaises(ValueError):
            tools['solve']([[1,1],[1,1]],[1,3])

    def test_keep_denominator(self):
        x=copy.deepcopy(self.x)
        x['calls'].pop()
        with self.assertRaises(ValueError):
            tools['derive'](x)

    def test_two_clocks(self):
        self.assertLess(self.rows['D-C']['mean_ms'],0)
        self.assertGreater(self.d['runner_span_for_context']['by_block']['D-C']['mean_ms'],0)

    def test_reference_result(self):
        self.assertEqual(self.d,json.loads((HOME/'analysis.json').read_text()))

    @unittest.skipUnless(archive,'optional owner archive')
    def test_all_log_events(self):
        data=capture['decode'](archive)
        self.assertEqual(capture['project'](data),self.x)
        # Both corrupted pair assignment and incomplete observations must stop the replay.
        for key,bad in [('reader','B'),('rc',101)]:
            altered=copy.deepcopy(data)
            altered['calls'][0][key]=bad
            with self.assertRaises(ValueError):
                capture['project'](altered)


if __name__=='__main__':
    unittest.main()
