from fractions import Fraction
import unittest

from portfolio_qp import solve_portfolio


class PortfolioQpTests(unittest.TestCase):
    def test_partial_affordable_allocation(self):
        result = solve_portfolio([1], [[1]], risk_aversion=0, caps=[1],
                                 resource_limits=[([2], 1)])
        self.assertEqual(result["weights"], (Fraction(1, 2),))
        self.assertEqual(result["value"], Fraction(1, 2))

    def test_merton_interior_reduction(self):
        # Exact unconstrained solution Sigma*w=mu/gamma lies inside all caps.
        result = solve_portfolio([Fraction(1, 5), Fraction(3, 20)], [[2, 1], [1, 2]],
                                 risk_aversion=1, caps=[1, 1])
        self.assertEqual(result["weights"], (Fraction(1, 12), Fraction(1, 30)))

    def test_correlated_spd_not_diagonally_dominant(self):
        cov = [[1, Fraction(9, 10), Fraction(9, 10)],
               [Fraction(9, 10), 1, Fraction(9, 10)],
               [Fraction(9, 10), Fraction(9, 10), 1]]
        result = solve_portfolio([Fraction(1, 5)] * 3, cov, risk_aversion=1, caps=[1] * 3)
        self.assertEqual(result["weights"], (Fraction(1, 14),) * 3)

    def test_budgeted_qp_kkt_solution(self):
        result = solve_portfolio([1, 1], [[1, 0], [0, 1]], risk_aversion=1,
                                 caps=[1, 1], resource_limits=[([2, 1], 1)])
        self.assertEqual(result["weights"], (Fraction(1, 5), Fraction(3, 5)))
        self.assertTrue(all(x >= 0 for x in result["multipliers"]))

    def test_negative_benefits_choose_idle(self):
        for gamma in (0, 1):
            result = solve_portfolio([-1, -2], [[1, 0], [0, 1]], risk_aversion=gamma, caps=[1, 1])
            self.assertEqual(result["weights"], (Fraction(0), Fraction(0)))
            self.assertEqual(result["idle"], 1)

    def test_unsupported_covariance_is_rejected(self):
        for cov in ([[1, 2], [2, 1]], [[1, 1], [1, 1]], [[1, 0], [1, 1]]):
            with self.assertRaises(ValueError):
                solve_portfolio([1, 1], cov, risk_aversion=1, caps=[1, 1])


if __name__ == "__main__":
    unittest.main()
