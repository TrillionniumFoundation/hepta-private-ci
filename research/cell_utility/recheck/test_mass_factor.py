import unittest
from itertools import combinations,product
from math import comb
import os
import zlib
from .mass_mesh import dec,nearest
from .mass_mesh_prepare import prepare
from .mass_mesh_check import bundle
from .mass_factor import send,expand,supply,rank,unrank,size


class Coding(unittest.TestCase):
    def test_domains(self):
        for N in range(8):
            for n in range(N+1):
                for b in (1,2,3):
                    count,width = size(n,N,b)
                    self.assertEqual(count,comb(N,n)*b**n)
                    seen = set()
                    for indices in combinations(range(N),n):
                        for pattern in product(range(b),repeat=n):
                            rows = list(zip(indices,pattern))
                            raw = rank(rows,N,b)
                            self.assertEqual(unrank(raw,n,N,b),rows)
                            seen.add(int.from_bytes(raw,"big"))
                    self.assertEqual(seen,set(range(count)))
                    if count<256**width:
                        with self.assertRaisesRegex(ValueError,"code point"):
                            unrank(count.to_bytes(width,"big"),n,N,b)
                    with self.assertRaisesRegex(ValueError,"code point"):
                        unrank(bytes(width+1),n,N,b)

    def test_nearest(self):
        for n in range(-100,101):
            self.assertEqual(nearest(n,4),round(n/2))

    def test_invalid(self):
        for rows in [[(1,3),(1,4)],[(4,0),(1,1)],[(712,1)],[(0,60)]]:
            with self.assertRaisesRegex(ValueError,"order"):
                rank(rows)


class Bind(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        root = os.environ["MASS"]
        cls.parts = [send(j,d) for j,d in enumerate(prepare(root))]
        cls.panel = dec(bundle(root))

    def test_label(self):
        old = self.parts[0]
        rows = unrank(old[34:],37)
        i,k = rows[0]
        rows[0] = i,(k+1)%60
        changed = [old[:34]+rank(rows)]+self.parts[1:]
        with self.assertRaisesRegex(ValueError,"approval"):
            supply(0,self.panel,changed)

    def test_peer(self):
        with self.assertRaisesRegex(ValueError,"source"):
            supply(2,self.panel,list(reversed(self.parts)))
        with self.assertRaisesRegex(ValueError,"panel"):
            supply(0,self.panel[:-1],self.parts)

    def test_overlap(self):
        rows = unrank(self.parts[1][34:],25)
        ix = unrank(self.parts[0][34:],37)[0][0]
        rows[0] = ix,rows[0][1]
        change = self.parts[1][:34]+rank(sorted(rows))
        seen = set()
        table = zlib.decompress(self.panel)
        expand(0,self.parts[0],table,seen)
        with self.assertRaisesRegex(ValueError,"overlap"):
            expand(1,change,table,seen)
        self.assertEqual(len(seen),37)
