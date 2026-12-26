from types import SimpleNamespace
from unittest import TestCase
from . import score as s

np=s.np


class Paired(TestCase):
    def test_padded(self):
        plan=SimpleNamespace(steps=np.ones((7,5),dtype=np.int32),cuts=np.zeros((7,512),dtype=np.int32))
        tape=np.zeros((53,479),dtype=np.uint8)
        arms=np.zeros(53,dtype=np.int8)
        arms[-1]=-1
        fees=np.array([22,479,480]+[127]*50)
        result=s.first(plan,tape,arms,fees)
        self.assertEqual(result.tolist(),[54,511,0]+[159]*49+[0])

    def test_both_signs(self):
        gains=np.asarray([50832,50832,-50832,0],dtype=np.int64)
        line=np.asarray([[54,0],[0,54],[0,54],[170,171]])
        row=s.tally(6144,"x",line,gains,b"")
        self.assertEqual(row["total"],s.audit.B)
        self.assertEqual(row["square"],3*s.audit.B**2)
        self.assertEqual((row["up"],row["down"],row["unchanged"]),(2,1,6141))

    def test_same(self):
        trial=SimpleNamespace(states=np.zeros(48,dtype=np.int32),evidence=dict(rows=48))
        arms=np.zeros((48,2),dtype=np.int8)
        record=s.d.describe(trial.evidence,arms)
        row=s.evaluate(None,None,trial,arms,record,(None,None,np.zeros(1,dtype=np.int64)),None)
        self.assertEqual(row["unchanged"],48)
        self.assertIsNone(row["earliest"])
        self.assertEqual(row["square"],0)
