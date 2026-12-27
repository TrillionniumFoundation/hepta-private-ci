import unittest
from .desk_link import frame, split, adjacency


class Setup(unittest.TestCase):
    def test_packing(self):
        for i in range(256):
            for triple in ((0,0,1),(1,58,59),(0,59,20)):
                b = frame(b"S",572,triple,i)
                self.assertEqual(split(b,572),(b"S",triple,i))
                self.assertEqual(len(b),6)
                with self.assertRaises(ValueError):
                    split(b,571)
        with self.assertRaises(ValueError):
            split(frame(b"R",46,(0,1,2),128),46)

    def test_topology(self):
        for m,n in enumerate((0,8,56)):
            self.assertEqual(sum(len(adjacency(i,m)) for i in range(8)),n)
            self.assertTrue(all(i not in adjacency(i,m) for i in range(8)))
