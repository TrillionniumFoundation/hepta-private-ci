"""Regression and rejection tests on collected trial observations."""
import copy
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import check_owner as review
from check_owner import INDEX,OUT,frames,parent,read

REPO=HERE.parents[2]


class Owner(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with patch.object(parent,'OUT',OUT),patch.object(parent,'LABEL_INDEX',INDEX):
            obs,plan,_=parent.observed(REPO,'SMALL')
        cls.rows,updates=parent.decode(obs,parent.reference('SMALL',plan,obs),16)
        cls.batches=review.batch(list(parent.abi_rows('0.1B',updates,steps=16)))
        cls.frames=frames(REPO,'0.1B')
        cls.obs=obs

    def test_full(self):
        actual=review.verify(REPO)
        self.assertEqual(actual,read(OUT/'RESULT.json'))
        self.assertEqual(actual['total'],dict(forwards=44,commits=308,readbacks=308,replays=308,
            vm_decisions=12,vm_lanes=96,vm_exits=15,altered_frames=96,owner_recoveries=111,
            reopened_batches=174,decision_calls=608,parent_calls=5856,retry_calls=1392,calls=7248))

    def test_vm_request_and_answer(self):
        for i in (6,325,326,517):
            wire=bytearray(self.frames)
            wire[i]^=1
            with self.assertRaisesRegex(ValueError,'VM and fresh'):
                review.stream(bytes(wire),'0.1B',self.batches)

    def test_nonzero_full_frame(self):
        # Even the full 192-byte response is not eligible when its child did not succeed.
        start=0
        while start<len(self.frames):
            length=int.from_bytes(self.frames[start+4:start+6],'big')
            if self.frames[start+3]!=0 and length==192:
                break
            start+=326+length
        self.assertLess(start,len(self.frames))
        wire=bytearray(self.frames)
        wire[start+3]=0
        with self.assertRaises(ValueError):
            review.stream(bytes(wire),'0.1B',self.batches)

    def test_generation(self):
        # The first generation uses identical shapes, but different prior states and model.
        batches=self.batches[:30]*2
        with self.assertRaisesRegex(ValueError,'VM and fresh'):
            review.stream(self.frames,'0.1B',batches)

    def test_owner_handover(self):
        self.assertEqual(review.retries(self.rows,self.obs['vm'],True),(47,78))
        for key in ['before','checkpoint','denials','generation','recoveries','rechecked']:
            values=copy.deepcopy(self.obs['vm'])
            row=values[2]
            row[key]={'before':row['after'],'checkpoint':values[1]['checkpoint'],'denials':{}}.get(key,0)
            with self.assertRaises(ValueError):
                review.retries(self.rows,values,True)

    def test_schedule(self):
        native=self.obs['native']
        review.transcript(native,self.batches,16,True,78)
        with self.assertRaisesRegex(ValueError,'reopen'):
            review.transcript(native,self.batches,16,False,78)
        with self.assertRaisesRegex(ValueError,'HIA replay'):
            review.transcript(dict(native,calls=native['calls']-8),self.batches,16,True,78)
        with self.assertRaisesRegex(ValueError,'HIA replay'):
            review.transcript(dict(native,transcript='0'*64),self.batches,16,True,78)

    def test_batch_order(self):
        bad=self.batches.copy()
        bad[-1],bad[-2]=bad[-2],bad[-1]
        with self.assertRaisesRegex(ValueError,'HIA decisions'):
            review.transcript(self.obs['native'],bad,16,True,78)


if __name__=='__main__':
    unittest.main()
