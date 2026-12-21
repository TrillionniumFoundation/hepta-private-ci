"""Five small mathematical failure-mode checks; no recorded model inputs."""
import sys
import unittest
from fractions import Fraction as F
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"source"))
import dual_bound_math as math


def vector(first=0, second=0):
    return [F(first),F(second)]+[F(0)]*145


class SupportBoundTests(unittest.TestCase):
    def test_box_excludes_while_large_ball_does_not(self):
        checks,_=math.support_checks(vector(1),F(2),vector(),F(1),F(100),vector(),vector())
        self.assertTrue(checks["box_only"]["contradiction"])
        self.assertFalse(checks["R4_only"]["contradiction"])

    def test_ball_excludes_while_large_box_does_not(self):
        checks,_=math.support_checks(vector(1),F(2),vector(),F(3),F(1),vector(),vector())
        self.assertFalse(checks["box_only"]["contradiction"])
        self.assertTrue(checks["R4_only"]["contradiction"])

    def test_intersection_bound_can_be_stronger_than_both_separate_bounds(self):
        # 3*x+y <= 1+1.1*sqrt(5) < 3.47 on |x|,|y|<=1 and norm<=1.1.
        checks,_=math.support_checks(vector(3,1),F(347,100),vector(),F(1),F(121,100),vector(),vector(1))
        self.assertFalse(checks["box_only"]["contradiction"])
        self.assertFalse(checks["R4_only"]["contradiction"])
        self.assertTrue(checks["fixed_dual_split"]["contradiction"])

    def test_negative_side_and_equality_cannot_pass_squared_test(self):
        for rhs in (F(-2),F(1)):
            checks,_=math.support_checks(vector(1),rhs,vector(),F(1),F(1),vector(),vector())
            self.assertFalse(any(row["contradiction"] for row in checks.values()))

    def test_exact_distributive_aggregation_keeps_action_blocks(self):
        h=[F(i-24,37) for i in range(48)]+[F(1)]
        a,b=F(7,19),F(11,23)
        together=[F(0)]*147
        math.add_form(together,h,[a-b,b,-a])
        separate=[F(0)]*147
        math.add_form(separate,h,[a,0,-a])
        math.add_form(separate,h,[-b,b,0])
        self.assertEqual(together,separate)
        self.assertEqual([together[48],together[97],together[146]],[a-b,b,-a])


if __name__=="__main__":unittest.main()
