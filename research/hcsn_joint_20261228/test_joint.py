"""Public receipt checks. No model, data or native runtime required."""
import json
from pathlib import Path
import unittest
from hashlib import sha256
import numpy as np
from tools.hcsn.retain_20261228.protocol import Dictionary,operations
from tools.hcsn.retain_20261228.field import EMPTY

HERE = Path(__file__).resolve().parent
WIDTHS = {'0.1B':1024,'0.5B':2048,'1B':2560}


def records(key):
    result = {r['size']:r for r in map(json.loads,(HERE/(key+'.jsonl')).read_text().splitlines())}
    if set(result)!=set(WIDTHS):
        raise ValueError('three scales')
    return result


class JointReceipts(unittest.TestCase):
    def test_rebuild_journal(self):
        book = Dictionary()
        transition = sha256()
        stamps = {}
        def state():
            return np.asarray(book.full(),dtype='u1').reshape(3,80).T
        stamps[0] = sha256(state().tobytes()).hexdigest()
        for i,(_,s,k,op,v) in enumerate(operations(),1):
            change = book.put(s,k,op,v)
            q = state()
            transition.update(np.array([i,s,k,*change,*q[k]],dtype='<i8').tobytes())
            stamps[i] = sha256(q.tobytes()).hexdigest()
        for r in records('results').values():
            self.assertEqual(r['operations'],968)
            self.assertEqual(r['invalid'],7)
            self.assertEqual(r['source_revisions'],book.revisions)
            self.assertEqual(transition.hexdigest(),r['transitions'])
            cp = {v['at']:v for v in r['checks']}
            for i,v in cp.items():
                self.assertEqual(stamps[i],v['symbols'])
            for a,b in [(0,720),(240,960),(960,964),(964,966)]:
                for field in ['drive','integer','live_rows','time','symbols']:
                    self.assertEqual(cp[a][field],cp[b][field])
            self.assertNotEqual(cp[240]['drive'],cp[480]['drive'])

    def test_transport(self):
        cases = records('results')
        self.assertEqual(len({x['trace'] for x in cases.values()}),1)
        for k,r in cases.items():
            d = WIDTHS[k]
            self.assertEqual(r['metadata']['width'],d)
            self.assertEqual(r['metadata']['q40_bytes'],d*4*3*8)
            self.assertAlmostEqual(r['quantization_bound'],32*np.sqrt((d+3*256)*1.5/d)+.5)
            self.assertLess(r['quantization_bound'],127)
            self.assertLessEqual(r['max_residual'],r['quantization_bound'])
            x = r['measure']
            n = sum(v['mixed'] for v in r['checks'])+r['operations']+32
            self.assertEqual(n,x['mixed'])
            for name,num in [('score_words',89),('control_words',32),('address_words',4),('updated_reads',3)]:
                self.assertEqual(x[name],num*n)
            for name in ['wrong_addresses','wrong_slots','changed_scores']:
                self.assertEqual(x[name],0)
            self.assertLess(max(x['error_time']+x['error_drive']),.0001)
            self.assertGreater(min(x['min_live'],x['min_old']),0)
            self.assertGreater(x['old_mapping_errors'],0)

    def test_control(self):
        exact = records('exact')
        for k,r in records('results').items():
            c = r['control']
            test = c['methods']['exact']
            self.assertTrue(test['exact_bytes'])
            self.assertEqual(test['choices_changed'],0)
            self.assertEqual(test['prefix_max'],0)
            self.assertGreater(test['suffix_effect'],0)
            self.assertGreater(c['methods']['direct']['max_head'],1.e-4)
            self.assertGreater(c['methods']['intermixed']['prefix_max'],0)
            self.assertEqual(c['reference']['steps'],32)
            self.assertEqual(len(c['reference']['heads']),7)
            self.assertTrue(exact[k]['same_geometry'])
            self.assertTrue(exact[k]['match_archive']['actions'])
            self.assertEqual(exact[k]['batch_change']['changed'],0)
            self.assertEqual(exact[k]['receipt']['tensors'],c['tensor_count'])
            self.assertEqual(exact[k]['receipt']['parameters'],c['sizes']['parameters'])

    def test_reachable_ties(self):
        changed = 0
        for r in records('stress').values():
            self.assertEqual(r['n'],234)
            self.assertEqual(r['original_archive_peak'],0)
            self.assertEqual(r['original_archive_decisions_changed'],0)
            c = r['cases']
            self.assertEqual(c['exact']['peak_vs_q24'],0)
            self.assertEqual(c['exact']['changed_vs_archive'],0)
            self.assertGreater(c['direct']['changed_vs_q24'],0)
            self.assertGreater(c['intermixed']['changed_vs_q24'],0)
            self.assertTrue(c['folded']['meets_error_hypothesis'])
            self.assertEqual(c['folded']['conditional_disagreements'],0)
            changed += c['folded']['changed_vs_q24']
        self.assertGreater(changed,0)


if __name__=='__main__':
    unittest.main()
