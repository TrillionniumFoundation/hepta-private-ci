import json
from pathlib import Path
import unittest
from .study import PRIMARY


class Record(unittest.TestCase):
    def test_cost_and_criteria(self):
        data = json.loads(Path(__file__).with_name('results.json').read_bytes())
        old = json.loads(Path(__file__).parents[1].joinpath('neural/results.json').read_bytes())
        self.assertEqual(data['base'],old['training'][0])
        gates = 0
        for k,domain in data['domains'].items():
            cost = data['cpu_ns'][k]
            for t in cost['tuning'].values():
                self.assertEqual(t['total'],t['setup']+t['optimizer'])
            self.assertAlmostEqual(domain['objectives']['frozen']['sgd'],data['base']['objective']['12'])
            for s,p in domain['panels'].items():
                self.assertTrue(p['withdrawal_exact'])
                for m in p['metrics'].values():
                    self.assertLessEqual(m['wins_for_primary']+m['losses_for_primary'],p['tasks'])
                for name,t in p['tests'].items():
                    gates += 1
                    self.assertAlmostEqual(t['delta'],p['metrics'][name]['task']-p['metrics'][PRIMARY]['task'])
                    self.assertEqual(t['passed'],t['interval'][0]>t['margin'])
                self.assertEqual(p['passed'],all(t['passed'] for t in p['tests'].values())
                                 and (s!='o4' or p['unseen']))
            self.assertEqual(domain['passed'],all(p['passed'] for p in domain['panels'].values()))
        self.assertEqual(gates,10)
        self.assertEqual(data['passed'],all(z['passed'] for z in data['domains'].values()))
        self.assertFalse(data['passed'])
