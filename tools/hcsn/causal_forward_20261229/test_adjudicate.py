"""Artificial fixtures for accounting and time gates, never published as outcomes."""
import unittest
from adjudicate import *
from window import _ids


class Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.f=frozen()

    def example(self,when=CUTOFF):
        data={}
        for i,r in enumerate(self.f['rows'],1):
            k=r['repo']
            v=dict(id=100+i,run_number=i,run_attempt=1,head_branch=r['branch'],event='push',
                   head_sha=f'{i:040x}',repository=dict(id=_ids[k],full_name=k),
                   workflow_id=r['workflow'],created_at=START,updated_at=START,status='completed',
                   conclusion='failure' if i<=6 else 'success')
            data[k]=dict(observed_at=when,pages=[dict(page=1,total_count=1,workflow_runs=[v])])
        return data

    def test_early(self):
        result=join(self.f,self.example(START),START)
        self.assertIsNone(result['evaluation'])
        self.assertFalse(result['final_window'])
        with self.assertRaises(ValueError):
            join(self.f,self.example(),START)

    def test_final(self):
        got=join(self.f,self.example(),CUTOFF)
        self.assertEqual(got['evaluation']['failures'],6)
        self.assertTrue(got['evaluation']['eligible'])
        self.assertEqual(got['evaluation']['metrics']['always']['c5']['false_positive'],20)
        self.assertEqual(got['evaluation']['metrics']['never']['c5']['false_negative'],6)
        self.assertEqual(len(got['evaluation']['metrics']),27)

    def test_survivorship(self):
        data=self.example()
        first=next(iter(data))
        prior=join(self.f,self.example(START),START)
        data[first]['pages']=[dict(page=1,total_count=0,workflow_runs=[])]
        v=join(self.f,data,CUTOFF,prior)
        self.assertEqual(v['facts'][first]['reason'],'previous_run_missing')
        self.assertEqual(v['evaluation']['n'],25)
        with self.assertRaises(ValueError):
            join(self.f,{},CUTOFF)

    def test_low_coverage(self):
        data=self.example()
        for k in list(data)[-6:]:
            data[k]['pages']=[]
        v=join(self.f,data,CUTOFF)
        self.assertFalse(v['evaluation']['eligible'])
        self.assertEqual(v['coverage']['unknown'],6)

    def test_ties(self):
        self.assertEqual(paired([0,0])['sign_p'],1.)
        self.assertEqual(paired([-1]*6)['sign_p'],1/32)
        self.assertFalse(paired([0,-1])['robust'])
        self.assertTrue(paired([-2,-1])['robust'])
        self.assertEqual(policy([1/6],[0])[0]['c5']['false_positive'],1)

if __name__=='__main__':
    unittest.main()
