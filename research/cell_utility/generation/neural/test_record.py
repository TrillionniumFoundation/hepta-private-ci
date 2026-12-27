import json
from pathlib import Path
from unittest import TestCase
import numpy as np
from .network import SEEDS,init,EPOCHS,BATCH


class Record(TestCase):
    def test_counts_and_controls(self):
        r = json.loads(Path(__file__).with_name("results.json").read_bytes())
        self.assertEqual([x['seed'] for x in r['training']],list(SEEDS))
        for i,entry in enumerate(r['training']):
            self.assertEqual(entry['parameters'],sum(x.size for x in init(entry['seed'])))
            self.assertEqual(entry['targets'],9885096)
            self.assertEqual(entry['updates'],EPOCHS*((entry['chunks']+BATCH-1)//BATCH))
            self.assertEqual(entry['optimizer_bytes'],2*entry['parameter_bytes'])
            note = r['cpu_ns']['runs'][i]['fit']
            self.assertEqual(note['loop'],sum(pair[0] for pair in note['epochs'].values()))
            self.assertGreaterEqual(note['total'],note['loop']+note['checks']+note['design'])
            for k,row in r['panels'][i].items():
                mass = row['mass']
                for side in ('prefix','transition','seen'):
                    other = 'unseen' if side=='seen' else 'new_'+side
                    self.assertEqual(mass[side]+mass[other],row['targets'])
                    for m in row['metrics'].values():
                        self.assertAlmostEqual(m['loss'],(m[side]*mass[side]+m[other]*mass[other])/row['targets'])
                self.assertAlmostEqual(row['metrics']['R']['new_prefix'],row['metrics']['half']['new_prefix'])
                self.assertAlmostEqual(row['metrics']['N']['new_prefix'],row['metrics']['single']['new_prefix'])

    def test_gates(self):
        r = json.loads(Path(__file__).with_name("results.json").read_bytes())
        for k,v in r['comparisons'].items():
            runs = [p[k]['metrics'] for p in r['panels']]
            for c,data in v['tests'].items():
                delta = [p[c]['macro']-p['R']['macro'] for p in runs]
                np.testing.assert_allclose(data['by_seed'],delta)
                self.assertAlmostEqual(data['mean'],np.mean(delta))
                self.assertEqual(data['passed'],data['adjusted'][0]>0)
            ok = all(p['R']['unseen']<min(p[c]['unseen'] for c in ('G','N')) for p in runs)
            self.assertEqual(ok,v['unseen'])
            self.assertEqual(v['passed'],ok and all(z['passed'] for z in v['tests'].values()))
        self.assertTrue(r['passed'] and all(z['passed'] for z in r['comparisons'].values()))
