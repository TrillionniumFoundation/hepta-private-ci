"""Independent exact arithmetic peer of the harmonic HJB certificate.

No author module is imported. Reciprocal jets are solved from derivatives of
V*W=1; portfolio polynomials are reconstructed from actual combined noises.
STOP witnesses additionally test different stopping times and obstacle signs.
"""

from fractions import Fraction as Q
import hashlib
import itertools
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
DOC = ROOT / "research/portfolio_control_v5/HARMONIC_HJB_RESIDUAL_AND_PORTFOLIO_CERTIFICATE.zh-CN.md"
AUTHOR = ROOT / "research/portfolio_control_v5/verify_harmonic_hjb_certificate.py"
AUTHOR_RESULT = ROOT / "audit/HARMONIC_HJB_CERTIFICATE_EXACT_CHECK_V1.json"
EXPECTED = {
    DOC: "1e29de6562c94f3e6d56b03e9a51b3b786a63da4796208fa43d09cfe894e84e6",
    AUTHOR: "ee4f1efbea824f7831e47a5bdf59476d23066905bec7bad37b2dc8b3dcf6591e",
    AUTHOR_RESULT: "a3fb06fa35f7faf662bae452f75b46ddc113f3cf8c18cad2f891a6bfa9972591",
}


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def dot(left, right):
    return sum((a * b for a, b in zip(left, right, strict=True)), Q(0))


def inverse_jet(value, first, second):
    inverse = 1 / value
    gradient = tuple(-entry * inverse / value for entry in first)
    hessian = tuple(
        tuple(-(second[i][j] * inverse + first[i] * gradient[j] + first[j] * gradient[i]) / value for j in range(3))
        for i in range(3)
    )
    assert value * inverse == 1
    for i in range(3):
        assert value * gradient[i] + first[i] * inverse == 0
        for j in range(3):
            assert value * hessian[i][j] + second[i][j] * inverse + first[i] * gradient[j] + first[j] * gradient[i] == 0
    return inverse, gradient, hessian


def reciprocal_checks():
    rates = ((Q(0), Q(0)), (Q(1), Q(1, 2)), (Q(2), Q(1)))
    noises = (((Q(1), Q(0)), (Q(0), Q(1))), ((Q(1), Q(1, 2)), (Q(1, 2), Q(1))), ((Q(1), Q(0)), (Q(1), Q(0))))
    drifts = ((Q(0), Q(0)), (Q(1), Q(-1)))
    gradients = ((Q(0), Q(0)), (Q(1), Q(0)), (Q(1), Q(-1)))
    second_space = (((Q(0), Q(0)), (Q(0), Q(0))), ((Q(-1), Q(0)), (Q(0), Q(-2))), ((Q(1), Q(1, 2)), (Q(1, 2), Q(-1))))
    count, envelopes = 0, 0
    for value, time, gradient, hessian in itertools.product((Q(1, 2), Q(1), Q(2)), (Q(-1), Q(0), Q(1)), gradients, second_space):
        first = (time, *gradient)
        second = ((Q(0), Q(0), Q(0)), (Q(0), *hessian[0]), (Q(0), *hessian[1]))
        w, wd, wh = inverse_jet(value, first, second)
        inverse_residuals, utility_residuals = [], []
        for drift, noise, (flow, discount) in itertools.product(drifts, noises, rates):
            covariance = tuple(tuple(dot(row, column) for column in noise) for row in noise)
            noise_loading = tuple(sum(noise[i][j] * gradient[i] for i in range(2)) for j in range(2))
            direct_u = time + dot(drift, gradient) + sum(covariance[i][j] * hessian[i][j] for i in range(2) for j in range(2)) / 2 + flow - discount * value - dot(noise_loading, noise_loading) / value
            direct_w = wd[0] + dot(drift, wd[1:]) + sum(covariance[i][j] * wh[i + 1][j + 1] for i in range(2) for j in range(2)) / 2 + discount * w - flow * w**2
            assert direct_w * value**2 + direct_u == 0
            inverse_residuals.append(direct_w)
            utility_residuals.append(direct_u)
            count += 1
        assert min(inverse_residuals) * value**2 == -max(utility_residuals)
        envelopes += 1
    assert (count, envelopes) == (1458, 81)
    return {"product_rule_reciprocal_jet_action_identities": count, "min_sup_envelope_identities": envelopes, "maximum_exact_difference": "0"}


def polynomial(function):
    c = function(Q(0))
    total = function(Q(1)) - c
    half = function(Q(1, 2)) - c
    a = 2 * total - 4 * half
    b = total - a
    assert function(Q(2)) == 4 * a + 2 * b + c
    return a, b, c


def portfolio_checks():
    def actual_noise_objective(p):
        sigma = (p + (1 - p) / 2, 1 - p)
        return Q(4, 3) * p + 2 * (1 - p) - dot(sigma, sigma)

    a, b, c = polynomial(actual_noise_objective)
    optimum = -b / (2 * a)
    assert a < 0 and optimum == Q(1, 3)
    value = actual_noise_objective(optimum)
    assert value == Q(8, 9)
    assert b + 2 * a * optimum == 0
    assert c - value == a * optimum**2
    grid = sorted({Q(i, 100) for i in range(101)} | {optimum})
    for p in grid:
        assert value - actual_noise_objective(p) == -a * (p - optimum) ** 2 >= 0
    no_cross = lambda p: Q(4, 3) * p + 2 * (1 - p) - (p**2 + Q(5, 4) * (1 - p) ** 2)
    no_risk = lambda p: Q(4, 3) * p + 2 * (1 - p) - ((p + (1 - p) / 2) ** 2 + (1 - p) ** 2) / 2
    wrong = []
    for function in (no_cross, no_risk):
        aa, bb, _ = polynomial(function)
        wrong.append(-bb / (2 * aa))
    assert wrong == [Q(11, 27), Q(1, 15)]
    gaps = [value - actual_noise_objective(p) for p in wrong]
    assert gaps == [Q(5, 729), Q(4, 45)]
    sigma = (optimum + (1 - optimum) / 2, 1 - optimum)
    simultaneous = dot(sigma, sigma)
    local_relaxed = optimum + (1 - optimum) * Q(5, 4)
    assert (simultaneous, local_relaxed) == (Q(8, 9), Q(7, 6))
    return {"univariate_coefficients_from_three_values": list(map(str, (a, b, c))), "global_complete_square_optimum": str(optimum), "grid_identities": len(grid), "incorrect_profile_optima": list(map(str, wrong)), "true_gaps": list(map(str, gaps)), "simultaneous_variance": str(simultaneous), "local_relaxed_variance": str(local_relaxed)}


def policy_bounds(author_rows):
    recreated = []
    tighter_passed = 0
    for terminal, best, horizon in itertools.product((Q(1), Q(2), Q(3)), (Q(0), Q(1, 2), Q(2)), (Q(1, 4), Q(1), Q(2))):
        for chosen in sorted({Q(0), best / 2, best}):
            optimal = 1 / (terminal + best * horizon)
            actual = 1 / (terminal + chosen * horizon)
            gap = actual - optimal
            for shift in (Q(-1, 16), Q(0), Q(1, 16)):
                candidate = optimal + shift
                assert candidate > 0
                terminal_error = abs(shift)
                uniform_residual = best * max(abs(2 * shift * optimal + shift**2), abs(2 * shift / terminal + shift**2))
                uniform_selector = (best - chosen) * (1 / terminal + shift) ** 2
                sharper = 2 * terminal_error + (2 * uniform_residual + uniform_selector) * horizon
                assert 0 <= gap <= sharper
                looser_residual = best * (2 * abs(shift) / terminal + shift**2)
                looser_selector = (best - chosen) * (1 / terminal + abs(shift)) ** 2
                looser = 2 * terminal_error + (2 * looser_residual + looser_selector) * horizon
                assert sharper <= looser
                assert candidate - optimal <= terminal_error + looser_residual * horizon
                assert actual - candidate <= terminal_error + (looser_residual + looser_selector) * horizon
                assert (best - chosen) * horizon <= looser / optimal**2
                recreated.append({"G": str(terminal), "best_rate": str(best), "policy_rate": str(chosen), "horizon": str(horizon), "value_shift": str(shift), "inverse_gap": str(gap), "certificate_gap_bound": str(looser)})
                tighter_passed += 1
    assert recreated == author_rows
    return {"author_rows_independently_reconstructed": len(recreated), "additional_exact_endpoint_sup_residual_bounds": tighter_passed}


def integral_sign_and_stop_checks():
    sign_rows, stop_rows = [], []
    for t, slope in itertools.product((Q(0), Q(1, 4), Q(1, 2), Q(3, 4)), (Q(-1), Q(0), Q(1))):
        terminal = Q(3)
        candidate = terminal + slope * (t - 1)
        error = candidate - terminal
        integral = slope * (1 - t)
        assert error == -integral
        sign_rows.append({"t": str(t), "candidate_time_derivative": str(slope), "error": str(error), "negative_integral": str(-integral)})
    for t in (Q(0), Q(1, 4), Q(1, 2), Q(3, 4), Q(1)):
        increasing_h = 1 + t
        increasing_v = increasing_h
        assert min(increasing_h - increasing_v, Q(1)) == 0
        assert max(increasing_h - increasing_v, Q(1)) != 0
        gap_waiting = Q(2) - increasing_v
        certificate = Q(1) * (1 - t)
        assert gap_waiting == certificate
        decreasing_h = 2 - t
        decreasing_v = Q(1)
        assert min(decreasing_h - decreasing_v, Q(0)) == 0
        assert decreasing_h - decreasing_v == 1 - t
        if t < 1:
            assert max(decreasing_h - decreasing_v, Q(0)) > 0
        stop_rows.append({"t": str(t), "increasing_stop_value": str(increasing_v), "wait_to_T_value": "2", "distinct_stopping_times_gap_and_tight_bound": str(gap_waiting), "decreasing_continue_value": str(decreasing_v), "decreasing_immediate_stop_gap": str(decreasing_h - decreasing_v)})
    return {"negative_integral_sign_cases": len(sign_rows), "sign_rows": sign_rows, "two_STOP_profiles_at_five_start_times": stop_rows, "global_STOP_optimality_reason": "h(t)=1+t is increasing so its earliest legal stopping time minimizes h; h(t)=2-t is decreasing so T minimizes h. These monotonicity arguments cover the complete continuous stopping-time domain, not only the five probe times.", "obstacle_max_sign_rejected": True, "different_stop_times_not_forced_equal": True}


def main():
    for path, pin in EXPECTED.items():
        assert sha(path) == pin
    original = json.loads(AUTHOR_RESULT.read_text())
    result = {
        "schema": "hepta.harmonic-hjb.independent-math-peer.v1",
        "status": "independent_algebra_and_proof_review_passed",
        "reviewed_pins": {str(path.relative_to(ROOT)): pin for path, pin in EXPECTED.items()},
        "reviewer_sha256": sha(Path(__file__)),
        "reciprocal": reciprocal_checks(),
        "portfolio": portfolio_checks(),
        "policy": policy_bounds(original["one_state_verification_bound"]["rows"]),
        "stopping_and_integral_sign": integral_sign_and_stop_checks(),
        "proof_findings": {
            "equation_12_integral_sign": "negative, independently checked",
            "all_policy_one_sided_bound": "Fpi>=infF>=-epsilon; apply the conditional expectation identity to each actual policy then take sup of v-Wpi",
            "fixed_selector_error": "Only the stated asymmetric value bounds are justified without arbitrarily small feasible selectors",
            "stopping_bound": "Use each policy's own stopping time; lower residual plus comparator v-h upper bound, candidate upper residual plus h-v upper bound",
            "curvature": "The -2 grad(V)grad(V)^T/V term remains in the true common-noise action covariance",
            "adopted_peer_correction": "Section5.2 now limits sum(pi_j L_j) to local randomization/relaxed-control or justified rapid switching. A root-once persistent policy coin needs its known index or belief in the decision state.",
            "full_domain_conditions": "All certificates are conditional on actual admissibility, positive bounded values, integrability and full-domain residual/terminal bounds. Training point residuals are insufficient.",
        },
        "scope": {
            "candidate_modules_imported": 0,
            "author_checker_executed": False,
            "Torch_imports": 0,
            "neural_calls": 0,
            "PDE_solver_calls": 0,
            "random_draws": 0,
            "optimizer_steps": 0,
            "actual_Hepta_continuous_kernel_or_sup_residual_certified": False,
            "frozen_scientific_source_modified": False,
        },
    }
    output = ROOT / "portfolio_math/HARMONIC_HJB_INDEPENDENT_PEER_V1.json"
    with output.open("x") as handle:
        json.dump(result, handle, indent=2, sort_keys=True)
        handle.write("\n")
    print(json.dumps({"output": str(output), "sha256": sha(output), "inverse_identities": result["reciprocal"]["product_rule_reciprocal_jet_action_identities"], "policy_rows": result["policy"]["author_rows_independently_reconstructed"], "stop_profiles": 2}))


if __name__ == "__main__":
    main()

