from concurrent.futures import ThreadPoolExecutor
from itertools import combinations
from multiprocessing import Pipe
from unittest import TestCase

from . import peer as p


class Integer:
    calls = ticks = 0

    def aggregate(self,rows):
        self.calls += 1
        return p.n.reference(rows)


class Peer(TestCase):
    def test_matches(self):
        for k in range(1,17):
            for tree in ((True,False) if k==16 else (True,)):
                ids = tuple(range(2,2*k+2,2))
                routes = [p.path(ids,t,tree) for t in ids]
                sends = [(i,j,n) for i,path in zip(ids,routes) for op,j,n in path if op in ("both","send")]
                gets = [(j,i,n) for i,path in zip(ids,routes) for op,j,n in path if op!="send"]
                self.assertEqual(sorted(sends),sorted(gets))
                self.assertEqual(len(sends),2*(k-1) if tree else 64)
        self.assertRaises(ArithmeticError,p.path,(4,4),4,True)
        self.assertRaises(ArithmeticError,p.path,(2,4),4,False)
        self.assertRaises(ArithmeticError,p.path,(2,4),3,True)

    def simulate(self,mode,k):
        ids = tuple(range(k))
        wide = p.n.ARMS
        zero = (0,)*wide
        high = (99,)*wide
        codec = p.basis.Codec.make((zero,high))
        links = {i:{} for i in ids}
        for i,j in combinations(ids,2):
            links[i][j],links[j][i] = Pipe()
        try:
            def gossip(i):
                m = p.PACKED if mode==p.DROP and i else mode
                return p.reduce(i,links[i],m+bytes(ids),(99*i,)*wide,Integer(),codec)
            with ThreadPoolExecutor(k) as pool:
                rows = list(pool.map(gossip,ids))
            for check,output in rows:
                data,payload,missing,flags,*_ = p.RECEIPT.unpack(check)
                self.assertEqual(flags,data)
                if mode==p.DROP:
                    self.assertIsNone(output)
                else:
                    self.assertEqual(p.PUBLICATION.unpack(output),(0,)+(99*sum(ids),)*wide)
        finally:
            for table in links.values():
                for c in table.values():
                    c.close()

    def test_tree(self):
        for k in (1,3,5,10,15):
            self.simulate(p.TREE,k)

    def test_rounds(self):
        for mode in (p.DROP,p.PACKED,p.RAW):
            self.simulate(mode,16)
