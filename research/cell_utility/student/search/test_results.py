import json
import unittest as ut
import numpy as np
from .evaluate import ARMS,HERE,gaps,group,summarize


class Archive(ut.TestCase):
    def test_margins(self):
        r = json.loads((HERE/'results.json').read_bytes())
        self.assertEqual(len(r['tests']),7)
        self.assertEqual(sum(s['passed'] for s in r['tests'].values()),3)
        for s in r['tests'].values():
            self.assertEqual(s['passed'],s['interval'][0]>0)
        self.assertFalse(r['passed'])
        x = {}
        for s,note in r['conditions']['recorded'].items():
            x[s] = {name:np.array([[v['account_exact'],v['account_reads']]]) for name,v in note['arms'].items()}
        for k,d in gaps(x,np.array([[0]])).items():
            self.assertAlmostEqual(r['tests'][k]['margin'],d.item())

    def test_underlying(self):
        for condition in json.loads((HERE/'results.json').read_bytes())['conditions'].values():
            for panel in condition.values():
                self.assertEqual(set(ARMS),set(panel['arms']))
                for k,row in panel['arms'].items():
                    self.assertEqual(sum(row['first_failure'].values()),132)
                    self.assertEqual(row['exact'],row['first_failure'].get('exact',0))
                    self.assertEqual(row['correct_items']+row['missed_items'],176)
                    self.assertLessEqual(row['correct_items']+row['extra_items'],row['reads'])
                    self.assertTrue(132<=row['reads']<=436)
                    if k=='one':
                        self.assertEqual(row['reads'],132)
                    elif not k.endswith('stop'):
                        self.assertEqual(row['reads'],436)

    def test_failures(self):
        cases = [({1},{1},{2}),({1},{1,2},{2}),({1,2},{1,2},{2}),({2},{2},{2})]
        self.assertEqual(summarize(cases)['first_failure'],dict(extra=1,missed_read=1,unread=1,exact=1))

    def test_nested(self):
        ids,items = [],[]
        for i in range(33):
            ids += [(i%23,i)]*4
            items += [({1} if i<23 else set(),{1},{1})]*4
        v = group(items,ids)
        self.assertAlmostEqual(v[:,0].mean(),18/23)
