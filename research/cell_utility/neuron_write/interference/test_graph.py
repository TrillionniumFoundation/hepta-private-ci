from itertools import product
from unittest import TestCase
from ..context.route import global_routes
from ..context.boundary import Clause
from ..scope.registry import MARK,Request
from .groups import partitions,analyse
from .index import Index


class Groups(TestCase):
    def test_counts(self):
        self.assertEqual(sum(1 for _ in partitions(range(8),2)),105)
        self.assertEqual(sum(1 for _ in partitions(range(14),7)),1716)
        with self.assertRaises(ValueError):
            list(partitions(range(7),2))

    def test_directed_risk(self):
        weights = {(i,j):int(i==0 and j==1) for i in range(4) for j in range(i+1,4)}
        g = analyse(4,2,[(0,1,2.),(0,1,.1),(1,0,.2)],weights)
        self.assertEqual((g["mean_changed"],g["mean_affected"]),("1","2/3"))
        self.assertEqual(g["blind"]["changed"],0)
        self.assertEqual(g["pass_all"],2)
        self.assertEqual(g["pass_global"],3)
        self.assertEqual(g["pass_individual"],11)
        self.assertEqual(g["count_hist"],{"0":2,"3":1})
        with self.assertRaises(ValueError):
            analyse(4,2,[(1,1,0.)],weights)

    def test_sparse_same_as_full(self):
        table = {(MARK,"ran"):frozenset({"go"}),("then",MARK,"ran"):frozenset({"stay"})}
        def gate(names):
            return Clause([Request(j,s+" ran","{} ran",s,"go",3,4)
                           for j,s in enumerate(names)],table)
        gates = [gate(["Lane","Red Lane"]),gate(["Lane"]),gate(["Red","Red"])]
        idx = Index(gates)
        for length in range(5):
            for seq in product(["red","Lane","then",".","ran"],repeat=length):
                s = " ".join(seq)
                self.assertEqual(idx.lookup(s,1,(0,2)),global_routes(gates,[s])[0])
                for i in range(3):
                    k,n = global_routes([gates[i]],[s])[0]
                    self.assertEqual(idx.lookup(s,i),(k if k<0 else k+32*i,n))
        for bogus in (True,-1,3,0.):
            with self.assertRaises(ValueError):
                idx.lookup("Lane ran",bogus)
            with self.assertRaises(ValueError):
                idx.lookup("Lane ran",0,[bogus])
