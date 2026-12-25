from fractions import Fraction as F
from itertools import permutations
import unittest
import numpy as np
from shared_affine_moments import EndpointMoments, InconsistentEndpoints, UnreachableEndpoints


def fixture():
    return [(f'sample-{i:04}',F(i-64,7),F(3,2)*F(i-64,7)-F(7,3)) for i in range(128)]


class SharedAffineMomentTests(unittest.TestCase):
    def test_four_shards_all_merge_orders(self):
        rows = fixture()
        central = EndpointMoments.from_rows('fixed-coordinate-reference-v1',rows)
        shards = [EndpointMoments.from_rows(central.contract,rows[i::4]) for i in range(4)]
        for order in permutations(shards):
            merged = order[0]
            for other in order[1:]:
                merged = merged.merge(other)
            self.assertEqual(merged,central)
            solution = merged.solve(1.7)
            self.assertEqual(solution.exact_scale,F(3,2))
            self.assertEqual(solution.exact_shift,-F(7,3))
            self.assertEqual(solution.exact_residual_sum_squares,0)
            self.assertEqual(solution.moments_digest,central.digest())
            m,c = solution.path.flow(1.7)
            np.testing.assert_allclose([m,c],[1.5,-7/3],rtol=2e-14,atol=2e-14)

    def test_inconsistent_new_endpoint_is_rejected(self):
        rows = fixture()
        sid,x,y = rows[-1]
        rows[-1] = sid,x,y+F(1,1000000)
        with self.assertRaises(InconsistentEndpoints):
            EndpointMoments.from_rows('fixed',rows).solve()
        with self.assertRaises(InconsistentEndpoints):
            EndpointMoments.from_rows('fixed',[('a',0,1),('b',0,2)]).solve()

    def test_nonpositive_shared_scale_is_unreachable(self):
        for rows in ([('a',0,1),('b',1,0)],[('a',0,2),('b',1,2)]):
            with self.assertRaises(UnreachableEndpoints):
                EndpointMoments.from_rows('fixed',rows).solve()

    def test_overlap_and_coordinate_mismatch_are_rejected(self):
        a = EndpointMoments.from_rows('v1',[('a',0,2)])
        b = EndpointMoments.from_rows('v2',[('b',1,3)])
        with self.assertRaises(ValueError):
            a.merge(a)
        with self.assertRaises(ValueError):
            a.merge(b)
        with self.assertRaises(ValueError):
            EndpointMoments.from_rows('v1',[('a',0,2),('a',1,3)])

    def test_single_input_selection_and_local_average_failure(self):
        a = EndpointMoments.from_rows('v1',[('a',0,2)])
        b = EndpointMoments.from_rows('v1',[('b',1,3)])
        local = [a.solve(),b.solve()]
        self.assertTrue(all(s.constraint_case=='one_distinct_input' for s in local))
        average = np.mean([s.path.flow(1) for s in local],axis=0)
        self.assertGreater(abs(average[1]-2),0.5)
        shared = a.merge(b).solve()
        self.assertEqual((shared.exact_scale,shared.exact_shift),(F(1),F(2)))

    def test_exact_parameter_grid(self):
        for scale in (F(1,7),F(1,2),F(1),F(3,2),F(3)):
            for shift in (F(-7,3),F(-1),F(0),F(1,11),F(3)):
                rows = [(str(i),F(i,5),scale*F(i,5)+shift) for i in range(-5,6)]
                result = EndpointMoments.from_rows('grid',rows).solve(2.0)
                self.assertEqual((result.exact_scale,result.exact_shift),(scale,shift))
                self.assertEqual(result.exact_residual_sum_squares,0)


if __name__=='__main__':
    unittest.main(verbosity=2)
