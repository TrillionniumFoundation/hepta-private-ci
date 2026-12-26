from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from ..policy import SIZE
from .book import Book,BITS,register,parse
from .topology import ALL,GRAPHS,Scheme,cost,combine


class Network(TestCase):
    def test_all_shortest(self):
        s = Scheme("four")
        r = s.metrics()
        self.assertEqual((r["max_out"],r["links"],r["diameter"],r["worst_lost"]),(4,186,3,0))
        for i in ALL:
            self.assertEqual(len(s.tree[i]),SIZE-1)
            for j in ALL:
                walk = s.paths[i][j]
                for a,b in walk:
                    self.assertIn(b,s.g[a])
                if i!=j:
                    self.assertEqual((walk[0][0],walk[-1][1]),(i,j))
                    self.assertEqual(walk[1:],s.paths[walk[0][1]][j])
        self.assertEqual(Scheme("star").metrics()["worst_lost"],47*46)

    def test_charge(self):
        for name in GRAPHS:
            s = Scheme(name)
            pkt = cost(s,[5]*SIZE,[(1,0,18,12)])
            t = combine([pkt])
            self.assertEqual(t["total"],SIZE*(SIZE-1)*5+18*len(s.paths[1][0])+12*len(s.paths[0][1]))

    def test_truncation(self):
        g = SimpleNamespace(names=[("foo",),("foo","foo")])
        for mode,width in BITS.items():
            packets = [register(mode,i,2,g) for i in ALL]
            for i in range(len(packets[0])):
                self.assertRaises(ValueError,parse,packets[0][:i],width)
            self.assertRaises(ValueError,Book,mode,packets,3)
            self.assertRaises(ValueError,Book,mode,packets[:-1],2)
            self.assertRaises(ValueError,Book,mode,packets+packets[:1],2)

    def test_collision_keeps_all(self):
        with patch(__package__+".book.zlib.crc32",return_value=0):
            records = [register("short24",i,1,SimpleNamespace(names=[(str(i),)])) for i in ALL]
            index = Book("short24",records,1)
            self.assertEqual(index.query(5,"3"),set(ALL)-{5})
