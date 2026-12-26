"""Synthetic grouping tests. No task file or evaluation seed is loaded."""
from collections import Counter
import unittest

from . import train as t


def sample(owner,source,j):
    a=t.a.a
    g=t.g
    observations=[g.host.Visible(i==j%3,False,False,0,0,0) for i in range(3)]
    state=tuple(a.State("cancel",(False,)*4,tuple(observations[:i])) for i in (1,2,3))
    return t.t.b.Record(source,owner,state,(j%3,))


class Grouping(unittest.TestCase):
    def test_rotation(self):
        data=[sample(owner,s,j) for owner in range(4) for s in range(3) for j in range(4+s)]
        grouped,note=t.match("air",data)
        self.assertEqual((note["used"],note["groups"]),(12,16))
        for mask in t.MASKS:
            ids=t.members(mask)
            assignments=[t.partition(grouped,mask,k) for k in range(len(ids))]
            for row,selected in zip(grouped,zip(*assignments),strict=True):
                self.assertEqual(Counter(selected),Counter(row[i] for i in ids))
        self.assertEqual(len(t.quota("air",data,7)),12)
        with self.assertRaises(ArithmeticError):
            t.match("air",[data[0]])

    def test_cold(self):
        retail=[sample(owner,s,j) for owner in range(5) for s in range(3) for j in range(12)]
        air=[sample(owner,s,j) for owner in range(3) for s in range(3) for j in range(4)]
        models,receipt=t.train(dict(retail=retail,air=air))
        self.assertEqual(len(models),30)
        self.assertEqual(len(set(w for k,w in models.items() if k.startswith("paired_"))),1)
        self.assertEqual(models["empty"],(0,)*85)
        self.assertTrue(receipt["update_remove_restore"]>0)
