"""P456 count and reduction regressions. No model is created."""
from pathlib import Path
import base64
import json
import runpy
import struct
import unittest
import zlib

M=runpy.run_path(str(Path(__file__).with_name('verify456.py')))
class Counts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.v,cls.h,cls.g=M['fixed']()
        cls.schedule={seed:M['addresses'](cls.v,seed) for seed in M['SEEDS']}
    def test_starts_all_seeds(self):
        for rec,(seed,milli) in zip(self.g['runs'],M['GRID']):
            w=self.schedule[seed]
            self.assertEqual(rec['starts'],w['starts'])
            self.assertEqual(rec['visits'],w['exposure'])
            self.assertEqual(sum(w['exposure']),104061)
            self.assertEqual(sum(i*n for i,n in enumerate(w['exposure'])),204800)
            self.assertEqual(w['starts'],w['prefixes'][-1])
    def test_p453_anchor(self):
        p=self.schedule[2931]
        self.assertEqual(p,self.h['windows'])
        h,g=M['hcsn'](self.h,(2931,3),p,self.g['bigram'])
        self.assertEqual(h['nll'],2.0790071242936263)
        self.assertIsNone(h['first_delta_sq'])
        self.assertIsNone(h['in_memory_reload_id_equal'])
        self.assertEqual(M['compare'](g,g)['nll'],0)
    def test_dual_encoding(self):
        raw=struct.pack('>48f',*self.h['test_groups'])
        compact=dict(test=self.h['test'],sums_f32be=base64.b64encode(raw).decode())
        self.assertEqual(M['groups'](compact),M['groups'](self.h))
    def test_short_tail_weight(self):
        a=[512.]*46+[66.,106.]
        b=[512.]*46+[33.,53.]
        d=M['compare'](a,b)
        self.assertAlmostEqual(d['nll'],86/23638)
        self.assertEqual(d['complete_nll'],0)
        self.assertEqual(d['tails_nll'],1)
        self.assertEqual(d['complete_signs']['tie'],46)
        self.assertEqual(d['tail_signs']['positive'],2)
    def test_selection_count(self):
        rows=[dict(nll=n)for n in (1.,0.,-2.)]
        stats=M['summarize'](rows)
        self.assertEqual(stats['median'],0)
        self.assertEqual(stats['mean'],-1/3)
        with self.assertRaises(ValueError):
            M['summarize'](rows[:2])
    def test_incomplete_record_has_five_statuses(self):
        pins=M['PINS']
        x=dict(stage='start',runs=[],schema='P456-v1',plan=pins['TRIAL456.md'],
               script=pins['matrix456.py'],driver=pins['../work442/run442.py'])
        status=M['verify'](base64.b64encode(zlib.compress(json.dumps(x).encode())))
        self.assertFalse(status['complete'])
        self.assertEqual(len(status['statuses']),5)
        self.assertNotIn('GRU_minus_HCSN',status)
if __name__=='__main__':
    unittest.main()
