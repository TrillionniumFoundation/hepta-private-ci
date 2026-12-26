from unittest import TestCase
from . import fit as f


class Match(TestCase):
    def test_cancel(self):
        data=dict(actions=[{7:(0,1000)},{3:(8,10),8:(4,6)}])
        self.assertEqual(f.compare(data,[7,3],[7,8]),[2,6])
        self.assertEqual(f.compare(data,[7,8],[7,8]),[0,0])

    def test_ambiguity(self):
        items=[dict(rule=[j]) for j in range(1,5)]
        values={(j,):dict(laws={f.B.O:dict(active=[60*f.G]*2)},
                          adversary=dict(interval=[0,0])) for j in range(1,5)}
        values[(4,)]["adversary"]["interval"]=[f.G,f.G]
        data=dict(actions=[{1:[6,8],2:[7,9],3:[2,5],4:[20,22]}])
        included,others=f.classify(values,items,data,items[0])
        self.assertEqual(included,1)
        self.assertEqual([z["result"] for z in others],["overlap","strictly_lower","risk_violation"])
