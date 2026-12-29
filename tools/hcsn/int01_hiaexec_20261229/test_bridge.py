"""Offline tests against original files. Run with REPO_ROOT and HEPTA_ROOT."""
import os
import sys
from pathlib import Path
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parent))
from replay import Validation,checked,stops,tamper,cases,encode
from observe import Lockstep


class TestBridge(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.repo=Path(os.environ['REPO_ROOT'])
        cls.v=Validation(cls.repo,Path(os.environ['HEPTA_ROOT']))

    def test_translation_boundary(self):
        self.assertEqual(self.v.denied,'E_HIA_INPUT')
        self.assertEqual(self.v.core.canonical_bytes,encode(self.v.copy))
        self.assertEqual(len(tamper(self.v)),6)

    def test_byte_echo_and_max(self):
        v=self.v
        for sign in (-1,1):
            hook=checked(v,v.e.pack(sign*v.s.M,sign*v.s.H,v.s.T,v.s.M-1),24)
            self.assertEqual((hook.stores,hook.rounds,hook.steps),(3,130,9578))
            self.assertEqual(hook.edges['divide->divide'],129)
        self.assertEqual(hook.terms[0].bit_length(),130)

    def test_errors_in_order(self):
        v=self.v
        M,H,T=v.s.M,v.s.H,v.s.T
        for n,args in enumerate([(M+1,H+1,T+1,0),(0,H+1,T+1,0),(0,0,T+1,0),(0,0,T,0)],2):
            hook=checked(v,v.e.pack(*args),24)
            self.assertEqual((n,0,0),(hook.status,hook.rounds,hook.stores))
        for n,m in [(0,0),(40,40),(0,24),(39,24),(40,23)]:
            self.assertEqual(checked(v,bytes(n),m).status,1)

    def test_three_sizes(self):
        done=set()
        for family,src,n,out in cases(self.v,self.repo):
            if out is not None and family not in done:
                checked(self.v,src,n,out)
                done.add(family)
        self.assertEqual(len(done),6)

    def test_byte_observer_detects_difference(self):
        v=self.v
        src=v.e.pack(123,-4,56,78)
        old=sys.monitoring.get_tool(3)
        with self.assertRaisesRegex(ValueError,'live root content'):
            with Lockstep(v,bytes(40),24).monitor():
                v.run(src)
        self.assertEqual(old,sys.monitoring.get_tool(3))
        checked(v,src,24)

    def test_limits_and_recovery(self):
        v=self.v
        ticks=checked(v,v.e.pack(7,42,2,1),24).store_ticks
        report=stops(v,ticks)
        self.assertEqual([r['stores_completed'] for r in report['interruptions'][:5]],[0,1,2,3,3])

    def test_alias_rejected(self):
        v=self.v
        doc=v.wrapper.as_dict()
        ops=doc['functions'][1]['blocks'][0]['ops']
        merging=[i for i in ops if i['op']=='borrow.mut']
        merging[1]['args']=merging[0]['args'][:]
        with self.assertRaises(v.reject):
            v.verify(encode(doc))


if __name__=='__main__':
    unittest.main()
