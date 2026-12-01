from fractions import Fraction as F
import unittest
from saved_attribution import decompose, margin_contributions


class SavedAttributionTests(unittest.TestCase):
    def test_inexact_value_and_flow_with_nonunit_edge_mass(self):
        graph = {'states': [{}, {}], 'initial': 0,
            'masks': [[True] * 6, [True] * 6],
            'terminal': [[0, 0, 0, 0, 1, -1], [0, 0, 0, 0, 3, -3]],
            'edges': [[[(F(3, 4), 1, F(1, 5))], [], []], [[], [], []]]}
        # True candidate reward is (3/4)*(3-1/5)=21/10. Inputs intentionally differ.
        work = {}
        result = decompose(graph, [4, 4], [1, 4], [F(6, 5), F(5, 2)],
                           [F(19, 10), F(14, 5)], [1, F(2, 3)], F(11, 16), work)
        self.assertEqual(result['action_sum'], F(29, 40))
        self.assertEqual(result['bellman_correction'], F(-1, 20))
        self.assertEqual(result['flow_correction'], F(1, 40))
        self.assertEqual(result['subtraction_correction'], F(-1, 80))
        self.assertEqual(result['observed_difference'], F(11, 16))
        self.assertEqual(result['exact_identity_residual'], 0)
        self.assertEqual(result['new_recursive_policy_or_occupancy_passes'], 0)
        self.assertEqual(work['flow_edge_products'], 1)

    def test_terminal_flip_with_explicit_readout_residual(self):
        old = [[0] * 49 for _ in range(4)]
        new = [list(row) for row in old]
        old[0][0] = F(3, 4)
        new[0][0] = F(1, 4)
        hidden = [1] + [0] * 48
        old_scores = [0, F(3, 4), -1, -1, F(1, 2), F(-1, 2)]
        new_scores = [0, F(5, 16), -1, -1, F(1, 2), F(-1, 2)]
        work = {}
        result = margin_contributions(old, new, hidden, old_scores, new_scores, 1, 4, work)
        self.assertEqual(result['old_margin'], F(-1, 4))
        self.assertEqual(result['new_margin'], F(3, 16))
        self.assertEqual(result['exact_coordinate_sum'], F(1, 2))
        self.assertEqual(result['recorded_floating_residual'], F(-1, 16))
        self.assertEqual(work['delta_margin_coordinate_products'], 49)
        self.assertEqual(result['ranking'][0], 0)


if __name__ == '__main__':
    unittest.main()
