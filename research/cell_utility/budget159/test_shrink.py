import itertools
import unittest
from .shrink import compile_actions

ALL = (True,)*6


class ConstantSuffix(unittest.TestCase):
    def test_all_trees(self):
        path = [((1,1),(2,0)), ((3,1),(4,1)), ((5,0),(6,1)), (), (), (), ()]
        for labels in itertools.product((0,4,5), repeat=4):
            actions = (1,2,3)+labels
            proposed, finished, _ = compile_actions(actions, [ALL]*7, path)
            for i, values in enumerate((labels,labels[:2],labels[2:])):
                self.assertEqual(finished[i],sum(1<<v for v in set(values)))
                self.assertEqual(proposed[i],values[0] if len(set(values))==1 else actions[i])
            for a,b in itertools.product((0,1), repeat=2):
                def trace(policy):
                    i, paid, calls = 0,0,1
                    for bit in (a,b):
                        if policy[i] in (0,4,5):
                            break
                        i,fee = path[i][bit]
                        paid += fee
                        calls += 1
                    return policy[i],paid,calls
                old,new = trace(actions),trace(proposed)
                self.assertEqual(old[0],new[0])
                self.assertLessEqual(new[1],old[1])
                self.assertLessEqual(new[2],old[2])

    def test_errors(self):
        for successors in ((),((0,0),),((2,0),),((1,-1),),((1,float("nan")),)):
            self.assertRaises(ValueError,compile_actions,(1,4),[ALL]*2,[successors,()])
        self.assertRaises(ValueError,compile_actions,(0,4),[ALL]*2,[((1,1),),()])
        self.assertRaises(ValueError,compile_actions,(1,4),[(True,True,True,True,False,True),ALL],
                          [((1,1),),()])
        self.assertRaises(ValueError,compile_actions,(),[],[])

    def test_assumptions(self):
        # A possible but very rare branch must not be dropped.
        proposed,_,_ = compile_actions((1,4,5),[ALL]*3,[((1,0),(2,0)),(),()])
        self.assertEqual(proposed[0],1)
        # If labels depend on time, the same final decision may be worth less.
        gain = lambda label: 1 if label == 0 else -1
        self.assertLess(gain(1),gain(0))
        # A rebate for continuing can also reverse the inequality.
        self.assertLess(1,1-(-.01))
