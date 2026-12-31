"""Six bounded exact-rational controls; no model, dataset, HIA, or owner use."""

import itertools
import unittest
from fractions import Fraction as F

from stable_joint_circuit_edit import (
    AffineCircuit,
    AffineEdit,
    ContractError,
    WeightedAnchoredQuadratic,
    absolute_ray_limit,
    combine_edits,
    evaluate_joint_ray,
    feasible_ray_limit,
    fixed_point,
    fixed_point_drift_bound,
    step_circuit,
    weighted_max_norm,
)


def signed_halfspace_cap(base, direction, weights, limit):
    """Independent oracle: intersect all signed linear inequalities."""
    upper = F(1)
    for signs in itertools.product((-1, 1), repeat=len(base)):
        intercept = sum((sign * weight * value for sign, weight, value in zip(signs, weights, base)), F(0))
        slope = sum((sign * weight * value for sign, weight, value in zip(signs, weights, direction)), F(0))
        if intercept > limit:
            raise ValueError("oracle requires a legal baseline")
        if slope > 0:
            upper = min(upper, (limit - intercept) / slope)
    return upper


def raw_objective(theta, rows, targets, weights, normalization, regularization, anchor):
    """Direct residual-square oracle; does not call the implementation objective."""
    total = F(0)
    for row_index in range(len(rows)):
        prediction = F(0)
        for column in range(len(theta)):
            prediction += rows[row_index][column] * theta[column]
        residual = prediction - targets[row_index]
        total += weights[row_index] * residual * residual / (2 * normalization)
    for column in range(len(theta)):
        difference = theta[column] - anchor[column]
        total += regularization * difference * difference / 2
    return total


def one_coordinate_objective():
    return WeightedAnchoredQuadratic(((1, 0),), (1,), (1,), 1, 0, (0, 0))


class StableJointCircuitControls(unittest.TestCase):
    def test_01_piecewise_cap_matches_all_signed_halfspaces(self):
        bases = (F(-1, 2), F(0), F(1, 2))
        directions = (-2, -1, 0, 1, 2)
        weights = (F(1), F(2))
        limits = (F(0), F(1, 2), F(1), F(2))
        cases = 0
        by_limit = {}
        for limit in limits:
            local = 0
            for base in itertools.product(bases, repeat=2):
                if sum((weight * abs(value) for value, weight in zip(base, weights)), F(0)) > limit:
                    continue
                for direction in itertools.product(directions, repeat=2):
                    with self.subTest(base=base, direction=direction, limit=limit):
                        actual = absolute_ray_limit(base, direction, weights, limit)
                        expected = signed_halfspace_cap(base, direction, weights, limit)
                        self.assertEqual(actual, expected)
                        self.assertGreaterEqual(actual, 0)
                        self.assertLessEqual(actual, 1)
                        at_cap = sum(
                            (weight * abs(value + actual * step) for value, step, weight in zip(base, direction, weights)),
                            F(0),
                        )
                        self.assertLessEqual(at_cap, limit)
                        if actual < 1:
                            beyond = (actual + 1) / 2
                            at_beyond = sum(
                                (weight * abs(value + beyond * step) for value, step, weight in zip(base, direction, weights)),
                                F(0),
                            )
                            self.assertGreater(at_beyond, limit)
                    cases += 1
                    local += 1
            by_limit[str(limit)] = local
        self.assertEqual(by_limit, {"0": 25, "1/2": 75, "1": 125, "2": 225})
        self.assertEqual(cases, 450)
        print(f"ROW_ORACLE_CASES={cases}; BY_LIMIT={by_limit}; SIGNED_HALFSPACES_PER_CASE=4", flush=True)

    def test_02_zero_crossing_uses_full_feasible_interval(self):
        actual = absolute_ray_limit((F(1, 2),), (-1,), (1,), F(3, 4))
        triangle_cap = (F(3, 4) - F(1, 2)) / 1
        self.assertEqual(actual, 1)
        self.assertEqual(triangle_cap, F(1, 4))
        self.assertLess(triangle_cap, actual)
        self.assertEqual(abs(F(1, 2) - actual), F(1, 2))
        print("ZERO_CROSSING_ALPHA=1; TRIANGLE_SUFFICIENT_ALPHA=1/4", flush=True)

    def test_03_common_domain_and_weighted_contraction_caps(self):
        scalar = AffineCircuit(((F(1, 2),),), (F(1, 4),), (1,), F(3, 4), 1)
        direction = AffineEdit(((F(-1, 2),),), (2,))
        cap = feasible_ray_limit(scalar, direction)
        self.assertEqual(cap, F(1, 6))
        endpoint = step_circuit(scalar, direction, cap)
        self.assertEqual(endpoint.A, ((F(5, 12),),))
        self.assertEqual(endpoint.b, (F(7, 12),))
        with self.assertRaises(ContractError):
            step_circuit(scalar, direction, cap + F(1, 100))

        weighted = AffineCircuit(((F(1, 4), 0), (0, F(1, 4))), (0, 0), (1, 2), F(1, 2), 1)
        cross = AffineEdit(((0, 1), (1, 0)), (0, 0))
        self.assertEqual(feasible_ray_limit(weighted, cross), F(1, 8))
        weighted_endpoint = step_circuit(weighted, cross, F(1, 8))
        self.assertEqual(
            sum((abs(value) * weight for value, weight in zip(weighted_endpoint.A[0], weighted.v)), F(0)),
            weighted.q * weighted.v[0],
        )
        with self.assertRaises(ContractError):
            step_circuit(weighted, cross, F(1, 8) + F(1, 100))
        print("DOMAIN_ALPHA=1/6; WEIGHTED_2D_ALPHA=1/8", flush=True)

    def test_04_fixed_point_bound_and_strict_cost_gate(self):
        baseline = AffineCircuit(((F(1, 4),),), (F(1, 8),), (1,), F(1, 2), F(1, 4))
        direction = AffineEdit(((1,),), (0,))
        objective = one_coordinate_objective()
        result = evaluate_joint_ray(baseline, (direction,), objective, F(1, 32))
        self.assertEqual(result.alpha_max, F(1, 4))
        self.assertEqual(result.alpha, F(1, 4))
        self.assertEqual(result.gain_slope, F(3, 4))
        self.assertEqual(result.curvature, 1)
        self.assertEqual(result.gross_gain, F(5, 32))
        self.assertEqual(result.net_lower_bound, F(1, 8))
        self.assertTrue(result.candidate_admissible)
        self.assertEqual(objective.value(baseline.theta) - objective.value(result.candidate.theta), result.gross_gain)
        equality = evaluate_joint_ray(baseline, (direction,), objective, F(5, 32))
        self.assertFalse(equality.candidate_admissible)
        self.assertEqual(equality.cost_upper, F(5, 32))
        self.assertEqual(equality.net_lower_bound, 0)
        old_fixed = fixed_point(baseline)
        new_fixed = fixed_point(result.candidate)
        self.assertEqual(old_fixed, (F(1, 6),))
        self.assertEqual(new_fixed, (F(1, 4),))
        drift = weighted_max_norm(tuple(new - old for new, old in zip(new_fixed, old_fixed)), baseline.v)
        bound = fixed_point_drift_bound(baseline, direction, result.alpha)
        self.assertEqual(drift, F(1, 12))
        self.assertEqual(drift, bound)
        print("GROSS_GAIN=5/32; COST=1/32; NET_LOWER_BOUND=1/8; FIXED_POINT_DRIFT=BOUND=1/12", flush=True)


    def test_05_joint_interference_and_aligned_regularized_objective(self):
        baseline = AffineCircuit(((0,),), (0,), (1,), F(9, 10), 1)
        individual = AffineEdit(((F(3, 2),),), (0,))
        objective = one_coordinate_objective()
        initial = raw_objective((F(0), F(0)), ((1, 0),), (1,), (1,), 1, 0, (0, 0))
        single_gain = initial - raw_objective((F(3, 2), F(0)), ((1, 0),), (1,), (1,), 1, 0, (0, 0))
        joint_unit_gain = initial - raw_objective((F(3), F(0)), ((1, 0),), (1,), (1,), 1, 0, (0, 0))
        self.assertEqual(single_gain, F(3, 8))
        self.assertEqual(joint_unit_gain, F(-3, 2))
        # These full steps illustrate objective interference, not feasible heads.
        with self.assertRaises(ContractError):
            step_circuit(baseline, individual, 1)
        result = evaluate_joint_ray(baseline, (individual, individual), objective, F(1, 10))
        self.assertEqual(result.direction.D, ((F(3),),))
        self.assertEqual(result.alpha, F(3, 10))
        self.assertEqual(result.candidate.A, ((F(9, 10),),))
        self.assertEqual(result.gross_gain, F(99, 200))
        self.assertEqual(result.net_lower_bound, F(79, 200))
        self.assertTrue(result.candidate_admissible)

        circuit = AffineCircuit(
            ((F(1, 4), 0), (0, F(1, 5))), (F(1, 10), F(-1, 10)), (1, 2), F(3, 4), 1
        )
        first = AffineEdit(((F(1, 10), F(1, 20)), (0, F(-1, 20))), (F(1, 25), 0))
        second = AffineEdit(((F(-1, 20), 0), (F(1, 40), F(1, 10))), (0, F(-1, 30)))
        rows = ((1, 0, 2, 0, 1, -1), (0, 1, 0, -1, 2, 1), (1, -1, 1, 1, 0, 2))
        targets = (F(1, 3), F(-2, 5), F(1, 7))
        weights = (1, 2, 4)
        normalization = F(7)
        regularization = F(3, 10)
        anchor = (0, F(1, 10), F(-1, 10), 0, F(1, 20), F(-1, 20))
        aligned = WeightedAnchoredQuadratic(rows, targets, weights, normalization, regularization, anchor)
        joint = combine_edits(circuit, (first, second))
        self.assertEqual(feasible_ray_limit(circuit, joint), 1)
        base_value = raw_objective(circuit.theta, rows, targets, weights, normalization, regularization, anchor)
        gain_slope, curvature = aligned.ray_terms(circuit.theta, joint.theta)
        cross_term = F(0)
        for index, row in enumerate(rows):
            first_projection = sum((entry * delta for entry, delta in zip(row, first.theta)), F(0))
            second_projection = sum((entry * delta for entry, delta in zip(row, second.theta)), F(0))
            cross_term += weights[index] * first_projection * second_projection / normalization
        cross_term += regularization * sum((left * right for left, right in zip(first.theta, second.theta)), F(0))
        self.assertNotEqual(cross_term, 0)
        comparisons = 0
        for alpha in (F(0), F(1, 4), F(1, 2), F(1)):
            gains = []
            for direction in (first, second, joint):
                theta = tuple(value + alpha * delta for value, delta in zip(circuit.theta, direction.theta))
                gains.append(base_value - raw_objective(theta, rows, targets, weights, normalization, regularization, anchor))
            self.assertEqual(gains[2], alpha * gain_slope - alpha * alpha * curvature / 2)
            self.assertEqual(gains[2], gains[0] + gains[1] - alpha * alpha * cross_term)
            self.assertEqual(aligned.value(step_circuit(circuit, joint, alpha).theta), base_value - gains[2])
            comparisons += 1
        self.assertEqual(comparisons, 4)
        print(
            "JOINT_ALPHA=3/10; JOINT_GROSS_GAIN=99/200; JOINT_NET_LOWER_BOUND=79/200; "
            f"ALIGNED_DIRECT_OBJECTIVE_ALPHAS={comparisons}; CROSS_TERM={cross_term}",
            flush=True,
        )


    def test_06_invalid_contracts_zero_curvature_and_quantized_boundary(self):
        def circuit(**overrides):
            arguments = {"A": ((0,),), "b": (0,), "v": (1,), "q": F(1, 2), "radius": 1}
            arguments.update(overrides)
            return AffineCircuit(**arguments)

        def objective(**overrides):
            arguments = {
                "X": ((1, 0),), "y": (1,), "weights": (1,),
                "normalization": 1, "regularization": 0, "anchor": (0, 0),
            }
            arguments.update(overrides)
            return WeightedAnchoredQuadratic(**arguments)

        baseline = circuit()
        direction = AffineEdit(((1,),), (0,))
        invalid = (
            ("bool matrix", lambda: circuit(A=((True,),))),
            ("float matrix", lambda: circuit(A=((0.0,),))),
            ("bool q", lambda: circuit(q=False)),
            ("float radius", lambda: circuit(radius=1.0)),
            ("empty matrix", lambda: circuit(A=())),
            ("nonsquare matrix", lambda: circuit(A=((0, 0),))),
            ("wrong bias", lambda: circuit(b=(0, 0))),
            ("zero weight", lambda: circuit(v=(0,))),
            ("negative weight", lambda: circuit(v=(-1,))),
            ("zero radius", lambda: circuit(radius=0)),
            ("negative q", lambda: circuit(q=F(-1, 10))),
            ("q equals one", lambda: circuit(q=1)),
            ("baseline contraction", lambda: circuit(A=((F(3, 4),),))),
            ("baseline domain", lambda: circuit(b=(2,))),
            ("float edit", lambda: AffineEdit(((1.0,),), (0,))),
            ("edit dimension", lambda: combine_edits(baseline, (AffineEdit(((0, 0), (0, 0)), (0, 0)),))),
            ("negative objective weight", lambda: objective(weights=(-1,))),
            ("zero objective weight total", lambda: objective(weights=(0,))),
            ("zero normalization", lambda: objective(normalization=0)),
            ("negative regularization", lambda: objective(regularization=-1)),
            ("float target", lambda: objective(y=(1.0,))),
            ("bool anchor", lambda: objective(anchor=(False, 0))),
            ("ragged objective", lambda: objective(X=((1, 0), (1,)), y=(1, 1), weights=(1, 1))),
            ("wrong objective target count", lambda: objective(y=(1, 1))),
            ("wrong objective coordinates", lambda: evaluate_joint_ray(baseline, (direction,), objective(X=((1,),), anchor=(0,)), 0)),
            ("negative cost", lambda: evaluate_joint_ray(baseline, (direction,), objective(), -1)),
            ("bool cost", lambda: evaluate_joint_ray(baseline, (direction,), objective(), True)),
            ("float step", lambda: step_circuit(baseline, direction, 0.1)),
            ("negative step", lambda: step_circuit(baseline, direction, -1)),
            ("row baseline infeasible", lambda: absolute_ray_limit((1,), (0,), (1,), 0)),
            ("row zero weight", lambda: absolute_ray_limit((0,), (1,), (0,), 1)),
        )
        for name, operation in invalid:
            with self.subTest(contract=name), self.assertRaises(ContractError):
                operation()

        flat = objective(X=((0, 0),), y=(3,))
        flat_result = evaluate_joint_ray(baseline, (direction,), flat, F(1, 7))
        self.assertEqual((flat_result.gain_slope, flat_result.curvature, flat_result.alpha), (0, 0, 0))
        self.assertFalse(flat_result.candidate_admissible)
        self.assertEqual(flat_result.cost_upper, F(1, 7))
        self.assertEqual(flat_result.net_lower_bound, F(-1, 7))
        empty_result = evaluate_joint_ray(baseline, (), objective(), F(1, 10))
        self.assertEqual((empty_result.alpha, empty_result.gross_gain), (0, 0))
        self.assertFalse(empty_result.candidate_admissible)
        self.assertEqual(empty_result.cost_upper, F(1, 10))
        zero_q = evaluate_joint_ray(circuit(q=0), (direction,), objective(), F(1, 11))
        self.assertEqual((zero_q.alpha_max, zero_q.alpha), (0, 0))
        self.assertFalse(zero_q.candidate_admissible)
        self.assertEqual(zero_q.cost_upper, F(1, 11))
        adverse = evaluate_joint_ray(baseline, (AffineEdit(((-1,),), (0,)),), objective(), F(1, 13))
        self.assertLess(adverse.gain_slope, 0)
        self.assertEqual(adverse.alpha, 0)
        self.assertEqual(adverse.cost_upper, F(1, 13))

        # Generic nearest-half-grid example, not an execution of Q24 or HIA.
        nominal = F(3, 10)
        circuit(A=((nominal,),), q=nominal)
        grid = F(1, 2)
        shifted = nominal / grid + F(1, 2)
        rounded = (shifted.numerator // shifted.denominator) * grid
        self.assertEqual(rounded, F(1, 2))
        with self.assertRaises(ContractError):
            circuit(A=((rounded,),), q=nominal)
        print(
            f"INVALID_CONTRACTS={len(invalid)}; FLAT_EMPTY_ZERO_Q_ADVERSE_COSTS_RETAINED; "
            "NOMINAL_A=3/10; ROUNDED_A=1/2; ACTUAL_ROUNDED_CONTRACTION_REJECTED",
            flush=True,
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
