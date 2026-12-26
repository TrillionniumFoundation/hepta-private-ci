from itertools import product
from random import Random
import unittest

if __package__:
    from .modes import cost, dynamic, modes, report
else:
    from modes import cost, dynamic, modes, report


def brute(trials,k):
    conflicts = []
    for i,row in enumerate(trials):
        for j,other in enumerate(trials[:i]):
            for (x,a),(w,b) in zip(row,other):
                if x!=w:
                    break
                if a!=b:
                    conflicts.append((i,j))
                    break
    return max(sum(z!=0 for z in colors) for colors in product(range(k+1),repeat=len(trials))
               if all(not colors[i] or colors[i]!=colors[j] for i,j in conflicts))


class Curves(unittest.TestCase):
    def test_all_assignments(self):
        source = Random(747)
        for run in range(45):
            trials = [[(source.randrange(2),source.randrange(3)) for _ in range(source.randint(1,4))]
                      for _ in range(6)]
            q = dynamic(trials)
            blocks = modes(trials)
            for size in (1,2,3):
                best = brute(trials,size)
                self.assertEqual(q[min(size,len(q)-1)],best)
                self.assertEqual(sum(map(len,blocks[:size])),best)

    def test_hidden_mode(self):
        rows = [[(0,0),(0,0)],[(0,0),(0,1)],[(0,1)],[(0,0)]]
        result = report(rows,[0,1,2,3],[0,0,1,1])
        self.assertEqual(result["coverage"],[0,2,3,4])
        self.assertEqual(result["bits"],2)
        self.assertEqual(result["feedback"]["total"],6)
        self.assertEqual(result["tagged_feedback"]["total"],0)

    def test_equal_history(self):
        rows = [[(1,0),(2,0)],[(0,0)],[(1,0)],[(1,0)]]
        self.assertEqual(dynamic(rows),[0,4])
        self.assertEqual(cost(rows,[0]*4)["total"],0)
