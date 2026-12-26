from unittest import TestCase
from .agent import Agent,Confirmation,play,proof,paths,weight


class Unavailable:
    def __len__(self):
        return 3

    def __getitem__(self,i):
        if i!=0:
            raise AssertionError("unbought status")
        return 0


class Decisions(TestCase):
    def test_no_side_channel(self):
        rows = [(1,3,2,15),(2,3,2,17),(11,3,2,12)]
        counts,trace = play(rows,Unavailable(),"high",8)
        self.assertEqual(trace,[1,0,0])
        self.assertEqual(counts[:5],[-11,1,0,1,2])
        self.assertEqual(counts[11],2)
        self.assertEqual(play(rows,[0,1,1],"high",8),play(rows,[0,0,0],"high",8))
        self.assertEqual(play(rows,[1,1,1],"none",8)[0][9],3)
        self.assertEqual(play(rows,[1,1,1],"gross",8)[0][8],6)

    def test_missing_and_consecutive(self):
        c = Confirmation(True)
        c.open(10)
        with self.assertRaises(ValueError):
            c.open(11)
        with self.assertRaises(ValueError):
            c.end()
        c.accept(11,bytes([10]))
        c.open(11)
        c.accept(12,b"\xff")
        c.end()
        self.assertEqual(c.confirmed,1)
        with self.assertRaises(ValueError):
            Agent("gross",8).observe(b"\xff\x00\x01",11)

    def test_weights_and_strict_price(self):
        records = [[t,3,2,12] for t in range(1,5)]
        observed = list(paths(records,8))
        self.assertEqual(len(observed),16)
        for p in range(5):
            self.assertEqual(sum(weight(q,p) for q,*_ in observed),256)
        self.assertFalse(Agent("frozen",12).propose(3,2))
        self.assertEqual(len(proof([])),3)
        with self.assertRaises(ValueError):
            proof(records+[[5,3,2,12]])
