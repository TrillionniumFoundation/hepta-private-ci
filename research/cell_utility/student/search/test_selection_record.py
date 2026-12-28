from unittest import TestCase
import json
from .host import HERE


class Results(TestCase):
    def test_record(self):
        log = json.loads((HERE/'selection_results.json').read_bytes())
        old = json.loads((HERE/'results.json').read_bytes())
        n = 0
        for cond,panels in log['conditions'].items():
            for s,group in panels.items():
                m = group['metrics']
                for name in ('mention','exhaust','rule'):
                    self.assertEqual(m[name],old['conditions'][cond][s]['arms'][name])
                self.assertEqual(m['first'],m['prior'])
                for name,v in m.items():
                    self.assertEqual(v['reads'],436)
                    self.assertEqual(v['missed_items']+v['correct_items'],176)
                    self.assertEqual(v['first_failure'].get('unread',0),0)
                for mode in ('trial','account'):
                    x,y = [group['limits'][label][mode] for label in ('local','detailed')]
                    self.assertLessEqual(x['deterministic'],x['randomized'])
                    self.assertLessEqual(x['deterministic'],y['deterministic'])
                    self.assertLessEqual(x['randomized'],y['randomized'])
                if cond=='recorded':
                    for k,t in log['tests'][s]['pairs'].items():
                        self.assertAlmostEqual(t['delta'],m['exact']['account_exact']-m[k]['account_exact'])
                        self.assertEqual(t['passed'],t['interval'][0]>0)
                        n += 1
        self.assertEqual(n,6)
        self.assertFalse(log['passed'])
