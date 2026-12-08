"""Independent review of operator-error propagation and its sharp example."""

from fractions import Fraction as Q
import hashlib
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    pins = {
        "research/portfolio_control_v5/HARMONIC_HJB_OPERATOR_ERROR_EXTENSION.zh-CN.md":
            "161e432d05282ab55f512e4fbbd0e711242aa27d9f47305fe2255f2d63965df4",
        "research/portfolio_control_v5/HARMONIC_HJB_RESIDUAL_AND_PORTFOLIO_CERTIFICATE.zh-CN.md":
            "1e29de6562c94f3e6d56b03e9a51b3b786a63da4796208fa43d09cfe894e84e6",
        "portfolio_math/verify_harmonic_hjb_operator_error_v1.py":
            "feac535536a7acae0c72a7f36e1c1bbf67e0d04f99bf4cdbe0cdaa469f23249c",
        "portfolio_math/HARMONIC_HJB_OPERATOR_ERROR_EXACT_V1.json":
            "4be3d2a5800459a1b18ef15a5f4c2f324cba401f7b20e66f7ab1eeab75806c2d",
    }
    for name, expected in pins.items():
        assert sha(ROOT / name) == expected
    original = json.loads((ROOT / "portfolio_math/HARMONIC_HJB_OPERATOR_ERROR_EXACT_V1.json").read_bytes())
    rows, one_error_failures, schedule_checks = [], 0, 0
    for error in (Q(1, 4), Q(1, 2), Q(1)):
        for start in (Q(0), Q(1, 4), Q(1, 2), Q(3, 4), Q(1)):
            duration = 1 - start
            # The state is the integral of the actual control. Its entire
            # attainable terminal interval is [-error*duration,+error*duration].
            # The terminal inverse value is affine and increasing in that state.
            best, chosen = 2 - error * duration, 2 + error * duration
            bound = 2 * error * duration
            assert 1 <= best <= chosen <= 3
            assert chosen - best == bound
            assert Q(1, 3) <= 1 / chosen <= 1 / best <= 1
            one_error_failures += bound > error * duration
            for positive_fraction in (Q(0), Q(1, 3), Q(1, 2), Q(1)):
                actual_terminal_state = error * duration * (2 * positive_fraction - 1)
                actual_value = 2 + actual_terminal_state
                assert actual_value - best == 2 * error * duration * positive_fraction
                assert best <= actual_value <= chosen
                schedule_checks += 1
            rows.append({"zeta": str(error), "t": str(start), "optimal_W": str(best),
                         "candidate_W": str(chosen), "actual_gap": str(bound),
                         "two_zeta_bound": str(bound)})
    assert rows == original["two_zeta_sharpness"]["rows"]
    assert one_error_failures == 12
    terminal_count = 0
    for actual in (Q(1, 2), Q(1), Q(2)):
        for offset in (Q(-1, 4), Q(0), Q(1, 4)):
            fitted = actual + offset
            assert fitted > 0
            for evaluation_error in (Q(-1, 8), Q(0), Q(1, 8)):
                candidate = 1 / fitted + evaluation_error
                discrepancy = abs(actual - fitted) / (actual * fitted)
                assert abs(1 / actual - 1 / fitted) == discrepancy
                assert candidate > 0 and abs(candidate - 1 / actual) <= abs(evaluation_error) + discrepancy
                terminal_count += 1
    assert terminal_count == 27
    # Omitted action: U'=flow, so the full-domain inverse optimum is 1/2,
    # while the retained zero-flow policy has inverse value 1.
    assert 1 / (Q(1) + Q(0)) - 1 / (Q(1) + Q(1)) == Q(1, 2)
    result = {
        "schema": "hepta.harmonic-hjb.operator-error-root-peer.v1",
        "status": "independent_proof_and_sharpness_review_passed",
        "reviewed_pins": pins, "reviewer_sha256": sha(Path(__file__)),
        "manual_proof_checks": {
            "same_domain": "True and approximate operators act on the same candidate v and exactly the same feasible action set. Uniform error is on all actions and relevant states, not only sampled or selected actions.",
            "comparator_side": "Fpi[v] >= Fhatpi[v]-zeta >= -epsilonhat-zeta for every feasible comparator. Insert this lower residual into the negative-integral identity separately for each comparator, then take the optimal infimum of W.",
            "candidate_side": "Fchosen[v] <= Fhatchosen[v]+zeta <= epsilonhat+etahat+zeta. Its own policy identity gives the opposite one-sided value bound.",
            "combined_coefficient": "The two sides add to 2epsilonhat+etahat+2zeta. Replacing both the residual and selector errors first yields a valid but unnecessarily looser 4zeta bound.",
            "coefficient_bound": "v_t cancels when only process coefficients change. Drift uses Euclidean Cauchy-Schwarz, covariance uses the Frobenius inner product, and the two preference terms use absolute scalar bounds. Both covariance matrices belong to the actual same-state generator; a latent sample covariance is not a substitute.",
            "diffusion_factor_bound": "Write SigmaSigmaT-ShatShatT=(Sigma-Shat)SigmaT+Shat(Sigma-Shat)T. Frobenius/operator submultiplicativity gives the stated bound only after matching Brownian coordinates and dimensions.",
            "terminal_bound": "Apply the exact reciprocal difference and the triangle inequality, with independently valid positive lower barriers for both payoffs.",
            "tightness": "For drift in [-zeta,zeta], every policy has terminal state in the integral interval. The affine inverse payoff reaches both extremes under the two constant controls. Thus the 2zeta*duration gap is globally sharp on this model, not inferred from the finite probes.",
            "stopping": "Continue the two one-sided estimates to each policy's own stopping time, using true boundary discrepancies; no equality of stopping times is assumed.",
            "reachable_domain": "The tight witness is stated on its finite-horizon reachable domain; v and terminal payoff stay positive there. It is not claimed to satisfy a positive global bound on all real states.",
            "missing_action": "Zero operator error on a strict action subset does not satisfy the theorem's common-action-set hypothesis; the omitted positive-flow action gives an exact 1/2 inverse-value gap.",
        },
        "actual_independent_checks": {"author_tight_rows_reconstructed": len(rows),
                                      "piecewise_control_schedule_identities": schedule_checks,
                                      "incorrect_single_error_bounds_rejected": one_error_failures,
                                      "terminal_reciprocal_checks": terminal_count},
        "author_coefficient_grid_observed_not_reexecuted": original["coefficient_errors"],
        "scope": {"author_module_imports": 0, "author_checker_executed": False,
                  "neural_calls": 0, "optimizer_steps": 0, "actual_Hepta_operator_error_certified": False,
                  "frozen_scientific_source_modified": False},
    }
    output = ROOT / "audit/HARMONIC_HJB_OPERATOR_ERROR_ROOT_PEER_V1.json"
    with output.open("x", encoding="utf-8") as handle:
        json.dump(result, handle, indent=2, sort_keys=True)
        handle.write("\n")
    print(json.dumps({"output": str(output), "sha256": sha(output),
                      "tight_rows": len(rows), "terminal_checks": terminal_count}))


if __name__ == "__main__":
    main()
