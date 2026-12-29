"""Tests restricted to the one numerical kernel, its own source and proof records."""
from copy import deepcopy
from dataclasses import replace
from pathlib import Path
import json
import os
import sys
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parent))
from audit import prepare,per_op,controls,cross,Match,START,END,OUT,sha,decode,kernel
from semantics import foreign,conditions,address_interval,left_exact,relation


class Temporal(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.repo=Path(os.environ['REPO_ROOT'])
        cls.artifact=Path(os.environ['TEMPORAL_ELF'])
        cls.m,cls.solver,cls.profile=prepare(cls.repo,cls.artifact)

    def test_exact_code(self):
        w=self.m.words
        self.assertEqual(w[0].address,START)
        self.assertEqual(sum(x.size for x in w),END-START)
        self.assertTrue(all(x.address+x.size==y.address for x,y in zip(w,w[1:])))
        self.assertIn('objdump',cross(self.artifact,w))
        self.assertEqual(len(self.profile['forms']),30)

    def test_refuses_fragment(self):
        raw,_=kernel(self.artifact)
        with self.assertRaisesRegex(ValueError,'fixed temporal kernel only'):
            decode(raw[:-1])

    def test_abi_and_bounds(self):
        engine=self.solver.Obligations()
        engine.check('abi','QF_BV',*foreign(self.m))
        engine.check('guards','QF_BV',*conditions(self.m))
        engine.check('interval','QF_LIA',*address_interval())
        engine.check('shift','QF_BV',*left_exact(self.m))
        self.assertEqual(sum(r['claims'] for r in engine.results.values()),43)

    def test_swapped_loop_slots(self):
        p=deepcopy(self.m.p)
        args=p.edges['divide'][1][1][1]
        args[10],args[11]=args[11],args[10]
        with self.assertRaisesRegex(ValueError,'layout mismatch'):
            Match(p,self.m.words,self.m.export).check()

    def test_wrong_phase(self):
        p=deepcopy(self.m.p)
        k='entry'
        p.edges[k][1].reverse()
        with self.assertRaises(ValueError):
            Match(p,self.m.words,self.m.export).check()

    def test_literal(self):
        p=deepcopy(self.m.p)
        p.code['entry'][1]=replace(p.code['entry'][1],imm=39)
        with self.assertRaisesRegex(ValueError,'layout mismatch'):
            Match(p,self.m.words,self.m.export).check()

    def test_model_negatives(self):
        results=controls(self.m,self.solver.Z3())
        self.assertEqual({r['counterexample'] for r in results.values()},{'sat'})
        self.assertEqual(len(results),6)

    def test_all_sites(self):
        emitted=list(per_op(self.m))
        proof=json.loads((OUT/'CHECK.json').read_text())
        self.assertEqual(len(emitted),299)
        self.assertEqual({name for name,_,_ in emitted},set(proof['vc']))
        self.assertEqual(proof['solver'],dict(groups=299,premises_sat=299,claims=798,
                                              counterexamples_unsat=299))
        self.assertEqual(proof['layout']['trap_guards'],152)
        self.assertEqual(proof['layout']['checked_targets'],212)


if __name__=='__main__':
    unittest.main()
