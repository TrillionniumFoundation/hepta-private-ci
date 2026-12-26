from types import SimpleNamespace
from unittest import TestCase
from . import select as s

np=s.np


class Visible(TestCase):
    def test_reference(self):
        peer=np.zeros((2*s.d.HISTORY,48),dtype=np.uint16)
        own=np.full_like(peer,3,dtype=np.uint8)
        host=s.live.old
        from ..student_teacher_survey.test_device import mock
        with s.live.compiled() as (dll,_):
            packet=mock()
            info=host.read("../student_teacher_round/polish")
            body=bytes.fromhex(info["packet"])
            book=host.read("price")["options"]["166"]
            model=SimpleNamespace(packet=packet,dll=dll,body=body,score=info["chosen"]["model"]["score"],
                                  tables={"166":host.roster(book,body)},controls={j:host.prior.policy(j) for j in s.TAGS})
            data,_=s.calibration(model,peer,own)
            self.assertEqual(max(data["classes"]),s.d.HISTORY)
            n=64*s.d.BATCH
            p=np.zeros((n,48),np.uint16)
            a=np.full((n,48),3,np.uint8)
            for tag in s.TAGS:
                one,_=s.host(model,p,a,tag,0)
                last,_=s.host(model,p,a,tag,s.d.BATCHES-1)
                self.assertTrue(np.array_equal(one,last))

    def test_charges(self):
        observations={tag:np.zeros(64*s.d.BATCH,np.uint8) for tag in s.TAGS}
        for row in observations.values():
            row[0]=1
        observations[90][32:34]=[5,2]
        charged,active=s.additions(observations)[90]
        self.assertEqual(charged.sum(),2)
        self.assertEqual(np.flatnonzero(active).tolist(),[33])
        observations[75][1]=2
        with self.assertRaises(ArithmeticError):
            s.additions(observations)
