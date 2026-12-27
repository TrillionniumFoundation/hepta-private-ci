from ledger import parse,inspect,Path,hashlib,json,GPT
import unittest,os
D=Path(__file__).resolve().parent
class Runs(unittest.TestCase):
    def test_fixture(self):
        line=r"\texttt{TR02-XYZ-001} & gpt-6-astra & raw & r1 & 0.4000 & 0 & 0 & 0 & 0 & PASS"
        self.assertEqual(parse(line),{('TR02-XYZ-001',GPT,'raw',1):(.4,'PASS',False)})
        for s in (line+'\n'+line,line.replace('PASS','QUAR(test)'),line.replace('raw','alien')):
            with self.assertRaises(AssertionError):parse(s)
    def test_summary(self):
        d=json.loads((D/'ledger.json').read_text())
        self.assertEqual(d['script'],hashlib.sha256((D/'ledger.py').read_bytes()).hexdigest())
        g=d['models'][GPT]
        self.assertEqual((d['ledger'],d['master'],g['matched'],g['not_in_master']),(234,194,14,28))
        self.assertEqual(sum(z['PASS']+z['QUAR'] for z in d['models'].values()),222)
        self.assertEqual(sum(d['unmatched_by_task'].values()),g['not_in_master'])
        self.assertEqual(d['disagreements'],[])
        p=d['gpt_pass']['average']
        for ref,c in p['versus'].items():
            for arm,t in c.items():
                self.assertEqual(sum(t[k] for k in ('up','down','equal')),5)
                self.assertAlmostEqual(t['avg'],p['macro'][arm]-p['macro'][ref],14)
    @unittest.skipUnless(os.environ.get('WSP_TOOLKIT'),'optional pinned source')
    def test_sources(self):
        path=Path(os.environ['WSP_TOOLKIT'])
        self.assertEqual(json.loads((D/'ledger.json').read_bytes()),inspect(path))
        configs=sorted((path/'results'/'runs').glob('paper2_openai_*.json'))
        self.assertEqual(len(configs),13)
        required={'task_id','arm','model','cli','sample','max_turns','worker','timeout_s'}
        for p in configs:
            for z in json.loads(p.read_bytes()):
                self.assertIn(set(z),(required,required|{'seed'}))
if __name__=='__main__':unittest.main()
