"""End-user check of the three bundled engines using no repository imports."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parent


def run(*args):
    raw = subprocess.check_output([sys.executable,'-B',str(ROOT/'hcsn_fast.py'),*args])
    doc = json.loads(raw)
    if not doc['research_only'] or doc['executes_actions'] or not doc['approximate']:
        raise AssertionError('expected offline numerical prediction')
    return doc['output']


class QuickChecks(unittest.TestCase):
    def test_advisory(self):
        for size in ('0.1B','0.5B','1B'):
            with self.subTest(size=size):
                data = run(size)
                self.assertEqual(data['proposal'],[1,3,4,0])
                self.assertEqual(len(data['signals']),7)
                self.assertEqual(data['margin_deferred'],[])
                self.assertEqual(run(size,'--base')['proposal'],[1,3,4,0])

    def test_english(self):
        for size in ('0.1B','0.5B','1B'):
            with self.subTest(size=size):
                result = run(size,'--text','bank account frozen','--text','lunch',
                             '--text','tire pressure','--text','flight status',
                             '--text','give a name')
                self.assertEqual(result['choices'],[1,2,3,4,0])

    def test_near_tie(self):
        near = [dict(outcome=[0]*4,fee=[0,0,0,.5021087527275085],legal=[0,0,0,1])]
        with tempfile.TemporaryDirectory() as tmp:
            f = Path(tmp)/'small.json'
            f.write_text(json.dumps(near))
            result = run('0.1B','--events',str(f))
        self.assertEqual(result['proposal'],[None])
        self.assertEqual(result['margin_deferred'],[0])

    def test_addresses(self):
        for size in ('0.1B','0.5B','1B'):
            keys = run(size,'--keys','0','1','732','733')
            self.assertEqual(keys['values'][-1],[0]*4)
            self.assertTrue(any(abs(x)>0 for x in keys['values'][0]))


if __name__=='__main__':
    unittest.main()
