"""Check theorem-bound arithmetic, including failures of stronger inferences."""
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from bounds import Domain, exact_increment_span_squared


def main():
    rows = []

    def check(name, condition, facts):
        if not condition:
            raise AssertionError(name)
        rows.append({"name": name, "passed": True,
                     "facts": {k: str(v) for k, v in facts.items()}})

    d = Domain(F(-7,20), 1, F(1,20), F(1,50), F(1,4))
    check("standardized_uniform_all_positive_probabilities",
          d.standardized_margin() == F(13,40),
          {"margin": d.standardized_margin(), "beta": d.beta})
    actual = Domain(-.35, 1., .05, .02, .25)
    check("declared_binary64_bound_words_inside_rational_envelope",
          actual.width <= d.width and actual.rho_min >= d.rho_min
          and actual.kappa_min >= d.kappa_min
          and actual.standardized_margin() >= F(13,40),
          {"width": actual.width, "rho_min": actual.rho_min,
           "kappa_min": actual.kappa_min, "margin": actual.standardized_margin()})
    eq = Domain(0, 2, F(1,20), 0, F(1,4))
    check("strict_margin_zero_is_rejected", not eq.standardized_admitted(),
          {"margin": eq.standardized_margin()})
    general = d.general_increment_margin(F(1,2), F(1,2), 4)
    check("balanced_fixed_increment_is_admitted", general > 0,
          {"margin": general})
    rare = d.general_increment_margin(F(1,1000), F(1,1000), 4)
    check("arbitrary_saved_increment_cannot_borrow_standardized_bound", rare < 0,
          {"margin": rare, "standardized_margin": d.standardized_margin()})
    narrow = d.general_increment_margin(F(49,100), F(51,100), F(399,100))
    check("probability_interval_and_span_lower_bound", narrow > 0,
          {"margin": narrow})
    span = exact_increment_span_squared(-1., 1.)
    check("exact_saved_word_span", span == 4, {"span_squared": span})
    fee = d.fee_invariance_margin(F(1,64))
    check("uniform_fee_invariant_example", fee >= 0, {"fee_max": F(1,64), "margin": fee})
    high = d.fee_invariance_margin(F(1,10))
    check("allowed_finite_fee_does_not_imply_infinite_domain_invariance", high < 0,
          {"fee_max": F(1,10), "margin": high})
    query = d.fee_invariance_margin(F(1,50))
    check("default_query_fee_requires_its_own_domain_argument", query < 0,
          {"fee_max": F(1,50), "margin": query})
    constants = d.residual_constants()
    check("exact_residual_and_policy_loss_constants",
          constants == {"value_residual": F(21), "policy_residual": F(840),
                        "policy_greedy": F(21)}, constants)
    rejected = 0
    for args in [(0,F(1,2),4), (F(1,2),1,4), (F(1,2),F(1,2),0)]:
        try:
            d.general_increment_margin(*args)
        except ValueError:
            rejected += 1
    check("invalid_general_domains_rejected", rejected == 3, {"rejected": rejected})
    root = Path(__file__).resolve().parent
    pins = {p.name: {"bytes": p.stat().st_size,
                    "sha256": hashlib.sha256(p.read_bytes()).hexdigest()}
            for p in (root/'bounds.py', root/'verify_bounds.py', root/'THEOREM_ZH.md')}
    print(json.dumps({"schema": "ndu.bellman.bound-arithmetic.v1", "passed": True,
        "checks": rows, "source": pins, "native_calls": 0, "neural_calls": 0,
        "scientific_samples": 0, "infinite_control_conditions_checked_on_actual_model": False,
        "float_solver_error_bound_claimed": False}, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
