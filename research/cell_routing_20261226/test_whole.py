import unittest
from itertools import combinations

from whole import cover, inspect, trial_optimum
from support import classify


class Tests(unittest.TestCase):
    def test_minimal(self):
        plans = {():[1], (1,):[2,3], (1,2):[3,4,5]}
        for m in range(0,64,2):
            good = [c for c,v in plans.items() if not any(m & 1<<i for i in v)]
            code,term = cover(m,(1,2))
            if good:
                self.assertEqual(code,min(good,key=len))
                self.assertIsNone(term)
            else:
                self.assertIsNone(code)
                self.assertIn(term,(3,4,5))
                while term:
                    self.assertTrue(m & 1<<term)
                    term //= 2

    def test_third_order(self):
        blocks = (2,4,16)
        for pair in combinations(blocks,2):
            self.assertIsNotNone(cover(sum(pair),(1,2))[0])
        self.assertEqual(cover(sum(blocks),(1,2)),(None,4))

    def test_inspection(self):
        stats = [dict(divisor=6,items=[[0,1],[2,1],[4,2]],
                      nodes={1:[6,2,2],2:[3,1,1],3:[3,3,3]})]
        self.assertEqual(inspect((),stats),[[3,"1/3",0]])
        self.assertEqual(inspect((1,),stats),[[2,"2/3",6]])

    def test_source_floor(self):
        board = {():[[1,"1/3",0],[0,"1/3",0]],
                 (1,):[[0,"1",10],[3,"1",10]],
                 (1,2):[[1,"2/3",13],[0,"1/3",12]]}
        self.assertEqual(trial_optimum(board,3,True),((1,2),2))
        self.assertEqual(trial_optimum(board,2,True),((),1))
        self.assertEqual(trial_optimum(board,3,False),((1,),3))

    def test_classes(self):
        for keys,supp,m,reason in [
            ([1,1],[1,0],6,"inconsistent_key"),
            ([0,1],[1,0],6,"no_reader"),
            ([0,1],[1,1],6,"routing"),
            ([0,1],[1,1],2,"reachable"),
        ]:
            self.assertEqual(classify(keys,[0,1],supp,m,(1,)),reason)


if __name__=="__main__":
    unittest.main()
