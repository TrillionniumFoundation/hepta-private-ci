"""Check separate-process diagnostics, exact transfer, and causal replay order."""
import copy
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import check_fresh as check
from check_fresh import INDEX,OUT,SCALE,expected,owner,parent,read,report

REPO=HERE.parents[2]


class Detached(unittest.TestCase):
    def test_preflight(self):
        prior=expected(REPO)
        self.assertEqual([dict(part=k[0],step=k[1],wire=report(*v)) for k,v in prior.items()],
                         read(OUT/'PREFLIGHT.json'))
        self.assertEqual(sum(len(data)-32 for _,data in prior.values()),7235)

    def test_full_failure(self):
        request,data=expected(REPO)[1,3]
        raw=data[32:]
        records=[]
        while raw:
            length=int.from_bytes(raw[4:6],'big')
            records.append((raw[3],raw[6:326],raw[326:326+length]))
            raw=raw[326+length:]
        self.assertEqual(len(records),16)
        self.assertEqual([r[0] for r in records],[10]*12+[20,21,22,0])
        self.assertEqual(records[-1][1],request)
        self.assertEqual(records[-1][1:],records[-2][1:])
        self.assertEqual(records[-3][2],records[-1][2][:81])


class Live(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with patch.object(parent,'OUT',OUT),patch.object(parent,'LABEL_INDEX',INDEX):
            cls.obs,plan,_=parent.observed(REPO,'SMALL')
        reference=parent.reference('SMALL',plan,cls.obs)
        rows,updates=parent.decode(cls.obs,reference,16)
        cls.batches=owner.batch(list(parent.abi_rows(SCALE,updates,steps=16)))

    def test_full(self):
        result=check.verify(REPO)
        self.assertEqual(result,read(OUT/'RESULT.json'))
        self.assertEqual((result['owner_exits'],result['negative_readbacks'],result['recovered_from_files']),
                         (2,9,2))
        self.assertEqual((result['native']['calls'],result['coupled']['vm_calls']),(5944,480))

    def test_changed_recovery(self):
        for key in ('request','wire','events'):
            obs=copy.deepcopy(self.obs)
            obs['cold'][0]['evidence']['wire'][key]='0'*64
            with self.assertRaisesRegex(ValueError,'separate owner'):
                check.live_captures(REPO,obs,self.batches,16)

    def test_changed_observations(self):
        for key in ('request','wire','events'):
            obs=copy.deepcopy(self.obs)
            obs['vm'][2]['wire'][key]='0'*64
            with self.assertRaisesRegex(ValueError,'live request'):
                check.live_captures(REPO,obs,self.batches,16)

    def test_changed_batch(self):
        batches=self.batches.copy()
        batches[32]=batches[33]
        with self.assertRaisesRegex(ValueError,'live request'):
            check.live_captures(REPO,self.obs,batches,16)

    def test_timing(self):
        meta=read(OUT/'JOBS.json')['SMALL']
        schedule=owner.schedule(16,True,((3,1),(3,2)))
        check.coupled(meta,self.obs,self.batches,schedule)
        with self.assertRaisesRegex(ValueError,'same-process'):
            check.coupled(meta,self.obs,self.batches,owner.schedule(16,True))


if __name__=='__main__':
    unittest.main()
