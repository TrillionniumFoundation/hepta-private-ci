"""Reject changed file records, replay identities, transition anchors and readback counters."""
import copy
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import check_cold as check
from check_cold import Exits,INDEX,OUT,job,parent,read,sha
REPO=HERE.parents[2]


class Cold(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with patch.object(parent,'OUT',OUT),patch.object(parent,'LABEL_INDEX',INDEX):
            obs,plan,_=parent.observed(REPO,'SMALL')
        cls.obs=obs
        cls.plan=plan
        cls.ref=parent.reference('SMALL',plan,obs)

    def verify(self,obs):
        return Exits.validate(obs,self.plan,self.ref,16,{})

    def test_full(self):
        result=check.verify(REPO)
        self.assertEqual(result,read(OUT/'RESULT.json'))
        totals=result['total']
        self.assertEqual((totals['owner_exits'],totals['recovered_from_files'],totals['negative_readbacks']),
                         (6,6,27))
        self.assertEqual((totals['calls'],totals['scalar_calls_after_restart']),(7368,120))

    def test_exits(self):
        self.assertEqual(self.verify(self.obs),((3,1),(3,2)))
        for k,v in [('code',0),('step',2),('reads',3),('rechecked',3),('part',2),('failures',[])]:
            obs=copy.deepcopy(self.obs)
            obs['cold'][0][k]=v
            with self.assertRaises(ValueError):
                self.verify(obs)

    def test_scoped_receipts(self):
        obs=copy.deepcopy(self.obs)
        old,new=obs['cold']
        self.assertEqual(old['saved']['row'],new['saved']['row'])
        new['saved']=old['saved']
        new['evidence']['record']=old['evidence']['record']
        with self.assertRaisesRegex(ValueError,'distinct scoped'):
            self.verify(obs)

    def test_stored_batch(self):
        for k in ('scores_q24','prediction_q24','input_q24'):
            obs=copy.deepcopy(self.obs)
            row=obs['cold'][0]
            row['saved']['row'][k][0]^=1
            row['evidence']['record']=sha(job.canonical(row['saved']))
            with self.assertRaisesRegex(ValueError,'model batch'):
                self.verify(obs)

    def test_rebuild(self):
        for k in ('latency_micros','observed_memory_bytes','process_peak_bytes'):
            obs=copy.deepcopy(self.obs)
            row=obs['cold'][0]
            row['saved']['row'][k]+=1
            obs[k][18]+=1
            row['evidence']['record']=sha(job.canonical(row['saved']))
            with self.assertRaisesRegex(ValueError,'independent CPU receipt'):
                self.verify(obs)

    def test_pending(self):
        obs=copy.deepcopy(self.obs)
        obs['cold'][0]['evidence']['anchor']=obs['vm'][2]['after']
        with self.assertRaisesRegex(ValueError,'pending continuity'):
            self.verify(obs)

    def test_prior_commit(self):
        obs=copy.deepcopy(self.obs)
        obs['cold'][1]['before']=obs['vm'][0]['after']
        with self.assertRaisesRegex(ValueError,'previous commit'):
            self.verify(obs)


if __name__=='__main__':
    unittest.main()
