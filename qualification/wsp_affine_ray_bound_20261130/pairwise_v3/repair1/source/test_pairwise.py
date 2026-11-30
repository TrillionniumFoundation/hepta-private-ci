from fractions import Fraction as F
import math
import unittest
import affine_envelope as A
import pairwise_alpha as P


class CommonAlphaControls(unittest.TestCase):
    def cells(self, triples):
        return [tuple(map(F, x)) for x in triples] + [(F(-10), F(0), F(0))] * (6 - len(triples))

    def test_joint_impossibility_without_individual_box_dominance(self):
        cells = self.cells([(-F(2,5), 1, 0), (F(3,5), -1, 0), (0, 0, 0)])
        # Action2 would require alpha<.4 and alpha>.6 simultaneously.
        self.assertIsNone(P.candidate_window(cells, [True,True,True,False,False,False], 2, 0, P.ONE_KEY, {}))
        self.assertLess(cells[0][0], 0)
        self.assertLess(cells[1][0] + cells[1][1], 0)

    def test_lowest_index_ties_and_adjacent_f64_words(self):
        cells = self.cells([(0,0,0), (-F(1,2),1,0)])
        legal = [True,True,False,False,False,False]
        half = P.key(.5)
        self.assertEqual(P.candidate_window(cells,legal,0,0,P.ONE_KEY,{}), (0,half))
        self.assertEqual(P.candidate_window(cells,legal,1,0,P.ONE_KEY,{}), (half+1,P.ONE_KEY))
        self.assertIsNone(P.candidate_window(cells,legal,1,half,half,{}))

    def test_real_feasible_interval_with_no_f64_parameter(self):
        cells = self.cells([(0,-1,0), (-A.ETA,1,0), (0,0,0)])
        # A real alpha in (0, eta) exists; no represented F64 alpha does.
        self.assertIsNone(P.candidate_window(cells,[True,True,True,False,False,False],2,0,1,{}))

    def test_error_bands_retain_every_adversarial_manufactured_winner(self):
        cells = self.cells([(0,F(1,3),F(1,16)), (F(1,4),-F(1,2),F(1,32)),
                            (-F(1,8),F(1,2),F(1,64))])
        legal = [True,True,True,False,False,False]
        windows = [P.candidate_window(cells,legal,a,0,P.ONE_KEY,{}) for a in range(3)]
        for i in range(33):
            alpha=F(i,32); k=P.key(float(alpha))
            for signs in range(8):
                scores=[a+b*alpha+e*(1 if signs&(1<<j) else -1) for j,(a,b,e) in enumerate(cells[:3])]
                winner=max(range(3),key=lambda a:(scores[a],-a))
                self.assertIsNotNone(windows[winner])
                self.assertTrue(windows[winner][0]<=k<=windows[winner][1])
        with self.assertRaises(ValueError):
            P.candidate_window(self.cells([(0,0,-1)]),[True,False,False,False,False,False],0,0,P.ONE_KEY,{})


if __name__=='__main__':
    unittest.main(verbosity=2)
