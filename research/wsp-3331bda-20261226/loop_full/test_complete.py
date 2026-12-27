import unittest
from pathlib import Path
import json
from run_full import pins,TASKS,HERE,tasks,existing
import tempfile

class Complete(unittest.TestCase):
    def test_pins(self):
        r=json.loads((HERE/'results.json').read_bytes())['pins']
        actual=pins()
        for k in ['protocol','previous','worker']:self.assertEqual(r[k],actual[k])
    def test_partition(self):
        cases=sum([tasks(i) for i in range(4)],[])
        self.assertEqual(len(cases),400)
        self.assertEqual(set(cases),{(task,i) for task in TASKS[2:] for i in range(200)})
    def test_results(self):
        prior=json.loads((HERE.parent/'loop_logic/results.json').read_bytes())
        r=json.loads((HERE/'results.json').read_bytes())
        self.assertEqual(set(r['tasks']),set(TASKS[2:]))
        for k,x in r['tasks'].items():
            y=prior['tasks'][k]
            for f in ['full_corpus','network']:self.assertEqual(x[f],y[f])
            self.assertEqual(x['overlap'],y['evaluated']['n'])
            self.assertEqual(x['coverage']['flags'],'E'*200)
            for j in ['loops','input_tokens']:
                z=x['coverage'][j]
                self.assertEqual(len(z),200)
                self.assertEqual(z[:x['overlap']],y['coverage'][j])
            for j in ['literal','metric','completed','n']:
                self.assertEqual(x['evaluated'][j],200)
                self.assertEqual(x['new'][j]+x['overlap'],200)
            self.assertEqual(x['evaluated']['cap'],0)
    def test_incomplete(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertIsNone(existing(Path(d),TASKS[-1],1))
if __name__=='__main__':unittest.main()
