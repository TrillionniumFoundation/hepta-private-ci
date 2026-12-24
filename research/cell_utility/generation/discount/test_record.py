from pathlib import Path
import json
from unittest import TestCase


class Recorded(TestCase):
    def test_same_sets(self):
        here = Path(__file__).parent
        r = json.loads((here/'results.json').read_bytes())
        teachers = json.loads((here.parent/'adaptation/results.json').read_bytes())['domains']
        neural = json.loads((here.parent/'neural/results.json').read_bytes())['panels']
        self.assertEqual(len(r['panels']),8)
        self.assertTrue(all(p['passed'] for p in r['panels'].values()) and r['passed'])
        tests = 0
        for k,p in r['panels'].items():
            a = p['metrics']
            if k in ('dev','test'):
                expected = sum(x[k]['metrics']['R']['macro'] for x in neural)/3
                self.assertEqual(p['targets'],neural[0][k]['targets'])
            else:
                d,s = k.split('_')
                b = teachers[d]['panels'][s]
                self.assertEqual(p['targets'],b['targets'])
                expected = b['metrics']['fresh_R']['task']
                if s=='o4':
                    self.assertLess(a['KN']['unseen'],a['G']['unseen'])
            self.assertAlmostEqual(a['R']['macro'],expected)
            for name,stat in p['tests'].items():
                tests += 1
                self.assertAlmostEqual(a[name]['macro']-a['KN']['macro'],stat['delta'])
                self.assertGreater(stat['interval'][0],0)
                self.assertEqual(stat['passed'],stat['interval'][0]>stat['margin'])
        self.assertEqual(tests,10)

    def test_excess(self):
        info = json.loads(Path(__file__).with_name("results.json").read_bytes())['counts']
        for k,c in info.items():
            self.assertEqual(c['layout']['plain'],c['layout']['kn'])
            self.assertEqual(c['excess']['5'],0)
            self.assertTrue(all(c['excess'][str(j)]>0 for j in range(5)))
            self.assertEqual(len(c['remaining']),8 if k=='sgd' else 2)
