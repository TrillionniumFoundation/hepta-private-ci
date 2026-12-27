from itertools import combinations
import unittest
import numpy as np
from .desk_forced import agreed,candidates


def partitions(ids):
    if not ids:
        yield ()
        return
    x = min(ids)
    for extra in combinations(sorted(ids-{x}),4):
        b = frozenset((x,)+extra)
        for rest in partitions(ids-b):
            yield (b,)+rest


class Agreement(unittest.TestCase):
    def test_small(self):
        for sizes in ((1,)*10,(3,)+(1,)*7,(4,)+(1,)*6,(3,3,1,1,1,1),(4,4,1,1),
                      (5,3,1,1),(3,3,3,1),(5,5),(6,4)):
            ids = set(range(sum(sizes)))
            blocks = []
            for k in sizes:
                j = sum(map(len,blocks))
                blocks.append(tuple(range(j,j+k)))
            valid = [p for p in partitions(ids) if all(any(b.issuperset(c) for b in p) for c in blocks)]
            for x in sorted(ids):
                expect = {tuple(sorted(b)) for p in valid for b in p if x in b}
                n,choices = candidates(blocks,x)
                self.assertEqual(n,len(expect))
                self.assertEqual(set(choices),expect)

    def test_forced(self):
        scores = np.zeros((6,5))
        choices = [(0,1,2,3,4),(0,1,2,3,5)]
        self.assertEqual(agreed(scores,0,choices),(0,2))
        scores[5,0] = 10
        self.assertEqual(agreed(scores,0,choices),(None,2))
        scores[0,1] = 3
        self.assertEqual(agreed(scores,0,choices),(1,2))
