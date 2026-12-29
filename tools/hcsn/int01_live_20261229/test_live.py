"""CPU-free archival checks. Execute from the repository root or set HCSN_ROOT."""
import copy
import json
import os
from pathlib import Path
import unittest
import verify_live as v
import verify_precision as p


class ReplayBoundary(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.repo=Path(os.environ.get('HCSN_ROOT','.'))
        read=lambda leaf:json.loads((v.OUT/leaf).read_bytes())
        cls.tree=read('TREE.json')
        cls.parent=json.loads((cls.repo/'research/hcsn_int01_host_main_20261229/HOST.json').read_bytes())
        cls.job=read('SMALL.json')
        cls.observed=cls.job['diagnostics']['observed']
        cls.original=json.loads((cls.repo/'research/hcsn_physical_frames_20261229/0.1B.json').read_bytes())
        cls.diag=read('DIAG_SMALL.json')['original']

    def test_complete_recomputation(self):
        self.assertEqual(v.check(self.repo),json.loads((v.OUT/'CHECK.json').read_bytes()))
        self.assertEqual(p.report(self.repo),json.loads((v.OUT/'PRECISION.json').read_bytes()))

    def test_command_and_scope(self):
        for key,val in [('passed',2),('failed',1),('filtered',332),('production',True),
                        ('activation',True),('tree_count',180),('all_names_sha256',''),('skip_names',['test'])]:
            with self.subTest(key=key),self.assertRaises(ValueError):
                v.qualify({**self.job,key:val},self.tree,self.parent)

    def test_nested_tests(self):
        job=copy.deepcopy(self.job)
        job['diagnostics']['exact']['nested_count']=1
        with self.assertRaises(ValueError):
            v.qualify(job,self.tree,self.parent)

    def test_one_worker_one_call(self):
        for path,bad in [(('starts',),2),(('finish','commits'),3),(('finish','calls'),28),
                         (('replays',),27),(('readbacks',),29),(('finish','anchor'),'f'*64)]:
            x=copy.deepcopy(self.observed)
            row=x
            for name in path[:-1]:
                row=row[name]
            row[path[-1]]=bad
            with self.subTest(path=path),self.assertRaises(ValueError):
                v.compare(x,self.original)

    def test_generation_link(self):
        for index,key,bad in [(2,'generation',1),(2,'weights',self.observed['records'][0]['weights']),
                              (2,'heads',self.observed['records'][0]['heads']),(1,'reads',6),
                              (1,'input','e'*64),(2,'before','f'*64),(2,'prediction','e'*64),
                              (2,'journal_witness',self.observed['records'][1]['journal_witness']),
                              (0,'forward_micros',0),(3,'process_peak_bytes',1)]:
            x=copy.deepcopy(self.observed)
            x['records'][index][key]=bad
            with self.subTest(index=index,key=key),self.assertRaises(ValueError):
                v.compare(x,self.original)

    def test_numerical_link(self):
        # Change a channel that has no direct effect on drive or forecast.
        x=copy.deepcopy(self.diag)
        x[0]['scores_q24'][26]+=1
        p.validate_path(x,self.original)
        with self.assertRaises(ValueError):
            p.verify_link(x,self.observed['records'])

    def test_state_digest(self):
        x=copy.deepcopy(self.diag)
        x[2]['state']='d'*64
        with self.assertRaises(ValueError):
            p.verify_link(x,self.observed['records'])

    def test_report_drift_without_silent_acceptance(self):
        x=copy.deepcopy(self.diag)
        x[0]['scores_q24'][26]+=1
        d=p.delta(x,self.diag)
        self.assertEqual(d['scores'],dict(n=112,different=1,max_abs=1/p.Q,max_q24=1))
        self.assertEqual(d['head_max_q24'],[0,0,0,0,0,0,1])

    def test_input_only(self):
        for label in v.CASES:
            plan=json.loads((v.OUT/(label+'_INPUT.json')).read_bytes())
            self.assertEqual(set(plan),{'encoder','worker','ids','patch','inputs','size'})
            self.assertEqual([len(row) for row in plan['inputs']],[32]*4)


if __name__=='__main__':
    unittest.main()
