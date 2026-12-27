import unittest
from fractions import Fraction as F
from ..direct_cancel_graph.edges import summarize,merge,predict
from ..direct_cancel_read.task import Case
from .tree import CELLS,reduce_tables,tune,weighted,grid


class Test(unittest.TestCase):
    def test_rotation(self):
        tables = [dict(summarize({}),**{"2":(i,i*i,0)}) for i in CELLS]
        activity = [0]*8
        for root in CELLS:
            out,report = reduce_tables(tables,root,1)
            self.assertEqual(out,[merge(tables)]*8)
            self.assertEqual(report["wire"],644)
            self.assertEqual(report["deliveries"],14)
            self.assertEqual(max(report["by_peer"]),276)
            self.assertEqual(sum(report["by_peer"]),1288)
            for i,x in enumerate(report["by_peer"]):
                activity[i] += x
        self.assertEqual(activity,[1288]*8)
        with self.assertRaises(ValueError):
            reduce_tables(tables[:-1],0,1)

    def test_prior(self):
        empty = summarize({})
        a = dict(empty,**{"2":(0,4,0)})
        b = dict(empty,**{"2":(0,32,0)})
        g = grid(a,b)
        self.assertEqual(g["local8"],g["raw/1"])
        self.assertEqual(g["norm/1"],a)
        self.assertEqual(grid(empty,b)["norm/2"],empty)
        self.assertNotEqual(grid(empty,b)["raw/2"],empty)
        with self.assertRaises(ValueError):
            weighted(b,a,F(1),"raw")

    def test_picks(self):
        key = ("F","2024-05-14")
        a = summarize({key:"available"})
        b = merge([a,summarize({key:"flying"})])
        x = Case((key,),1,False,False,False)
        for style in ("raw","norm"):
            self.assertEqual(tune(a,b,[])[style]["weight"],"0")
            self.assertEqual(tune(a,b,[(x,"refer")])[style]["weight"],"2")
            self.assertEqual(tune(a,b,[(x,"decline")])[style]["weight"],"0")
        # No sharing, identical proportions. Higher confidence is from
        # the weaker relative prior, with no new status observation.
        self.assertNotEqual(predict(x,a),predict(x,grid(a,b)["local8"]))
