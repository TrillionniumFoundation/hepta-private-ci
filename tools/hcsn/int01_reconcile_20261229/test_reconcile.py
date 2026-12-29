"""Independent replay, non-vacuity and negative controls with no host privileges."""
import json
from pathlib import Path
import sys
import tempfile
import unittest

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import reconcile as check
from reconcile import edge,eq,OUT,read,S,F,trunc
from solver import Z3

REPO=HERE.parents[2]


class Reconcile(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.original,cls.extra=edge.corpus(REPO)
        cls.groups=cls.original+cls.extra

    def test_all(self):
        self.assertEqual(check.verify(REPO),read(OUT/'RESULT.json'))

    def test_hypothesis_mutants(self):
        # Each changed hypothesis has a model, as opposed to the original counterexamples.
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)
            eq.prove(REPO,export=path)
            smt=Z3()
            for name,src,dst in [
                ('increment','(+ base 1)','base'),
                ('decrement','(- base 1)','base'),
                ('clock','(<= 1 t0)','(<= 0 t0)'),
                ('memory_witness','(= next1 137438953472)','(= next1 next0)'),
                ('prediction_witness','(= next1 137438953472)','(= next1 next0)')]:
                with self.subTest(name=name):
                    script=(path/(name+'.smt2')).read_text()
                    self.assertEqual(script.count(src),1)
                    self.assertEqual(smt.solve(script.replace(src,dst)),['sat','sat'])

    def test_hidden_state(self):
        n=0
        for req,answer in self.original:
            for i in range(8):
                changed=bytearray(answer)
                changed[24*i+15]^=1
                x=int.from_bytes(changed[24*i:24*i+16],'big',signed=True)
                q=int.from_bytes(answer[24*i+16:24*i+24],'big',signed=True)
                self.assertEqual(trunc(x,F),q)
                with self.assertRaisesRegex(ValueError,'arithmetic'):
                    edge.inspect([(req,bytes(changed))])
                n+=1
        self.assertEqual(n,608)

    def test_short_full_failure(self):
        log=read(OUT/'RUST.log')
        job=read(OUT/'JOB.json')
        counts=job['all']['counts']
        for k,v in [('status',22),('returned_bytes',16895),('committed_sha256','0'*64),
                    ('counts',[88,0]+counts[2:])]:
            with self.subTest(name=k),self.assertRaisesRegex(ValueError,'Rust transcript'):
                check.transcript({**log,k:v},job,self.groups,counts,check.SCRIPT)
        with self.assertRaisesRegex(ValueError,'Rust transcript'):
            check.transcript(log,job,self.groups[::-1],counts,check.SCRIPT)

    def test_priors(self):
        obs=json.loads((check.small.OUT/'SMALL.log').read_bytes().split(b'RESULT ')[1].splitlines()[0])
        obs=obs['diagnostics']['observed']
        rows=map(json.loads,(REPO/'research/hcsn_int01_native_20261229/ABI.jsonl').read_bytes().splitlines())
        lookup={(r['size'],r['generation'],r['index'],r['partition']):frame
                for r,frame in zip([r for r in rows if r['lane']==0],self.original,strict=True)}
        self.assertEqual(len(check.bind(obs,'0.1B',lookup)),2)
        with self.assertRaisesRegex(ValueError,'provider request'):
            check.bind(obs,'1B',lookup)
        k=('0.1B',2,2,1)
        altered=bytearray(lookup[k][1])
        altered[-9]^=1
        with self.assertRaisesRegex(ValueError,'previous state bytes'):
            check.bind(obs,'0.1B',{**lookup,k:(lookup[k][0],bytes(altered))})
        obs['cold'][0]['evidence']['wire']=obs['cold'][1]['evidence']['wire']
        with self.assertRaisesRegex(ValueError,'writer evidence'):
            check.bind(obs,'0.1B',lookup)

    def test_time(self):
        reachable=[p for p in self.extra if int.from_bytes(p[0][32:40],'big')<=S-2]
        self.assertEqual(len(reachable),10)
        self.assertEqual(edge.inspect(reachable)['counts'][9],12)
        self.assertEqual(edge.inspect(self.extra)['counts'][9],18)

    def test_same_projection(self):
        rows=read(OUT/'WITNESS.json')
        for tau,trial in check.swaps(rows).items():
            x,y=trial['same_q24_at']
            self.assertEqual(x^y,1)
            self.assertEqual((trunc(x,F),trunc(y,F)),(1,1))
            e=trial['last_dt']
            d=trial['last_drive']
            self.assertEqual([trunc(int(tau)*v+e*d*F,int(tau)+e) for v in (x,y)],[F-1,F])
        rows[2]['next1']=rows[2]['next0']
        with self.assertRaisesRegex(ValueError,'reachable trajectories'):
            check.swaps(rows)

    def test_binary64_loss(self):
        prior=-949178*F
        modified=prior^1
        self.assertEqual(trunc(modified,F),-949177)
        self.assertEqual(int(modified/F),-949178)

    def test_identical_replies(self):
        cases=check.aliases.records(REPO)
        self.assertEqual(cases,read(OUT/'ALIASES.json'))
        self.assertEqual(cases['counts'],dict(same_all=8,different_q24=644,only_q61=21844))
        for item in cases['matches']:
            src=bytes.fromhex(item['source'])
            reply=bytes.fromhex(item['reply'])
            before=bytearray(src)
            before[item['offset']]^=1
            self.assertIn((bytes(before),reply),self.original)
            self.assertEqual(edge.inspect([(src,reply)])['rows'],8)
            self.assertNotEqual(check.sha(src),item['original'])

    def test_solver_evidence(self):
        controls=read(OUT/'EQUIVALENCE.json')['groups']
        controls['projection']['premise']='unsat'
        with self.assertRaisesRegex(ValueError,'conditional proof'):
            check.tallies(controls,12,52)


if __name__=='__main__':
    unittest.main()

