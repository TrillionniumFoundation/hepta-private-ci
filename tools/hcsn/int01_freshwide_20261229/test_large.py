"""Reject cross-size substitution, swapped scopes and incorrect live failure accounting."""
from copy import deepcopy
from pathlib import Path
import sys
import unittest
from unittest.mock import patch
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import large_check as check
from large_check import CASES,INDEX,OUT,expected,owner,parent,read

REPO=HERE.parents[2]


class Large(unittest.TestCase):
    def load(self,label):
        with patch.object(parent,'OUT',OUT),patch.object(parent,'LABEL_INDEX',INDEX):
            obs,plan,_=parent.observed(REPO,label)
        reference=parent.reference(label,plan,obs)
        _,updates=parent.decode(obs,reference,3)
        return obs,plan,reference,owner.batch(list(parent.abi_rows(CASES[label],updates,steps=3)))

    def test_joint(self):
        results=check.verify(REPO)
        self.assertEqual(results,read(OUT/'RESULT.json'))
        t=results['total']
        self.assertEqual((t['forwards'],t['vm_calls'],t['native_calls'],t['owner_exits']),(12,128,1904,4))
        self.assertEqual((t['negative_readbacks'],t['main_actual_exits'],t['main_rejected']),(18,30,94))

    def test_own_packets(self):
        actual={k:expected(REPO,k) for k in CASES}
        for key in actual['HALF']:
            left=actual['HALF'][key]
            right=actual['ONE'][key]
            self.assertEqual(left[1][:32],right[1][:32])
            self.assertNotEqual(left[0],right[0])
            self.assertNotEqual(left[1][-192:],right[1][-192:])

    def test_exit(self):
        for label in CASES:
            data=expected(REPO,label)[1,3][1][32:]
            values=[]
            while data:
                length=int.from_bytes(data[4:6],'big')
                values.append((data[3],data[6:326],data[326:326+length]))
                data=data[326+length:]
            self.assertEqual([r[0] for r in values],[10]*12+[20,21,22,0])
            self.assertEqual(values[-1][1:],values[-2][1:])
            self.assertEqual(values[-1][2][:81],values[-3][2])

    def test_other_model(self):
        data,plan,ref,batches=self.load('HALF')
        other=self.load('ONE')
        with self.assertRaisesRegex(ValueError,'real provider'):
            check.frames(REPO,'HALF',other[3],data,3)
        with self.assertRaisesRegex(ValueError,'saved model'):
            check.recovery(data,other[2],plan,3)
        with self.assertRaisesRegex(ValueError,'V1 receipt'):
            check.recovery(data,ref,other[1],3)

    def test_tags(self):
        original,plan,ref,batches=self.load('HALF')
        for field in ('request','wire','events'):
            data=deepcopy(original)
            data['cold'][0]['evidence']['wire'][field]='0'*64
            with self.assertRaisesRegex(ValueError,'pending and fresh'):
                check.recovery(data,ref,plan,3)
        original['cold'][0]['evidence']['tag']='projection'
        with self.assertRaisesRegex(ValueError,'pending and fresh'):
            check.recovery(original,ref,plan,3)

    def test_missed_exit_reopens(self):
        data,plan,ref,batches=self.load('HALF')
        with self.assertRaisesRegex(ValueError,'reopen schedule'):
            owner.transcript(data['native'],batches,3,False,53,((3,1),(3,2)))


if __name__=='__main__':
    unittest.main()
