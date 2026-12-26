import unittest

from . import lex as t


class Mapping(unittest.TestCase):
    def test_round_trip(self):
        for names in (t.KNOWN,t.NEW):
            for order in t.ALL:
                for minimal in (True,False):
                    archived=t.pack(names,order,minimal)
                    self.assertEqual(t.resolve(archived),{k:t.VOCAB[i]
                        for k,i in zip(names,order,strict=True)})
        self.assertEqual(len(t.pack(t.KNOWN,range(4))),33)
        self.assertEqual(len(t.pack(t.NEW,range(4),True)),33)

    def test_context_only(self):
        text={"cancel both holds":1,"return all loans":1}
        allowed,slots=t.training(text)
        seen=t.observations(text,allowed,t.ALL[0])
        self.assertEqual(len(seen),2)
        self.assertEqual(slots,{1})
        self.assertEqual(t.infer(t.FULL),(0,0,0,0))
        for k,prob in t.stages(seen):
            self.assertEqual(sum(prob.values()),2**k)

    def test_ambiguous(self):
        allowed,_=t.training(["return all X","cancel all X"])
        mask=t.mask("surrender each X",allowed)
        self.assertEqual(t.infer(mask)[1],0)
        self.assertEqual(t.infer(mask)[2],4)

    def test_incomplete(self):
        self.assertEqual(t.apply(5,(1,0,4,0)),5)
        self.assertEqual(t.apply(9,(1,0,4,0)),1)
        with self.assertRaises(ValueError):
            t.resolve(t.pack(t.KNOWN,range(4))+b"garbage")
