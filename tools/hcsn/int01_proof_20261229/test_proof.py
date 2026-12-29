"""Reproducibility checks and negative controls, all local and non-mutating."""
import json
import os
from pathlib import Path
import tempfile
import unittest

from solver import Obligations,Z3
from ssa import *
from audit import analyze
from mutations import run
from execute import interpret,pack


class Source(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text=load(Path(os.environ.get('HCSN_ROOT','.')))
        cls.program=Program(cls.text)

    def test_accounting(self):
        data=json.loads((OUT/'COVERAGE.json').read_bytes())
        self.assertEqual(data['syntax'],self.program.counts())
        by_line=[line for group in data['categories'].values() for line in group['lines']]
        actual=[n for n,row in enumerate(self.text.splitlines(),1) if row.startswith('  ')]
        self.assertEqual(sorted(by_line),actual)
        self.assertEqual(len(actual),308)

    def test_solver_and_export(self):
        with tempfile.TemporaryDirectory() as tmp:
            dest=Path(tmp)
            summary,coverage,results=analyze(self.program,dest)
            self.assertEqual(results,json.loads((OUT/'VC.json').read_bytes()))
            self.assertEqual(coverage,json.loads((OUT/'COVERAGE.json').read_bytes()))
            self.assertEqual(summary['obligations'],178)
            self.assertEqual(summary['asserted_properties'],2703)
            files=list(dest.glob('*.smt2'))
            self.assertEqual(len(files),178)
            for f in files:
                self.assertEqual(sha(f.read_bytes()),results[f.stem]['smt2'])
            chosen=['full_product_ring','prefix_130','borrow_and_select','two_signed_truncations']
            body='(reset)\n'.join((dest/(k+'.smt2')).read_text() for k in chosen)
            self.assertEqual(body,(OUT/'FOUR.smt2').read_text())
            self.assertEqual(Z3().solve(body),['sat','unsat']*4)

    def test_counterexamples(self):
        self.assertEqual(run(self.text),json.loads((OUT/'MUTATIONS.json').read_bytes()))

    def test_reject_inconsistent_premise(self):
        with self.assertRaisesRegex(ValueError,'unsat'):
            Obligations().check('vacuous','QF_LIA',[],['false'],['true'])

    def test_reject_solver_syntax_error(self):
        with self.assertRaisesRegex(ValueError,'SMT error'):
            Z3().solve('(assert unknown_symbol)\n(check-sat)')

    def test_ssa_scope(self):
        with self.assertRaises((ValueError,KeyError)):
            Program(self.text.replace('int.add.wrap(v34,v37)','int.add.wrap(v14,v37)'))

    def test_invalid_mask(self):
        with self.assertRaisesRegex(ValueError,'low mask'):
            analyze(Program(self.text.replace('v239:u64 = const() {"value":31}','v239:u64 = const() {"value":30}')))

    def test_buffer_order(self):
        p=self.program
        for a,b in [(39,24),(40,25),(0,0)]:
            self.assertEqual(interpret(p,bytes(a),b),(1,bytes([165])*b))
        for src,status in [(pack(M+1,H+1,0,0),2),(pack(M,H+1,0,0),3),(pack(M,H,0,0),4),(pack(M,H,T,0),5)]:
            self.assertEqual(interpret(p,src,24),(status,bytes([165])*24))

    def test_full_width_and_remainder(self):
        data=json.loads((OUT/'EXAMPLES.json').read_bytes())
        self.assertEqual(len(data),2)
        for example in data:
            rows=[]
            status,out=interpret(self.program,bytes.fromhex(example['input_hex']),24,trace=rows)
            self.assertEqual((status,out.hex()),(0,example['output_hex']))
            self.assertEqual(rows,example['steps'])
            self.assertEqual([x['counter'] for x in rows],list(range(130,0,-1)))
        self.assertEqual(int(data[0]['steps'][-1]['prefix']).bit_length(),130)
        self.assertGreater(int(data[1]['steps'][-1]['r']),0)


if __name__=='__main__':
    unittest.main()
