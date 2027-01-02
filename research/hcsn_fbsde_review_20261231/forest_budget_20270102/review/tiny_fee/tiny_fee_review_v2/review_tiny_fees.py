"""Targeted review only; not the root's frozen qualification panel."""
from pathlib import Path
from fractions import Fraction
import copy
import hashlib
import importlib.util
import json
import math
import sys

from mpmath import mp

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "source"))
import forest_budget_feedback as candidate

REFERENCE = HERE.parent / "independent_reference.py"
spec = importlib.util.spec_from_file_location("independent_reference_review", REFERENCE)
reference = importlib.util.module_from_spec(spec)
spec.loader.exec_module(reference)

def one(name, fee, dual, used=0, budget=0):
    cell = dict(beta=.2, diffusion=.5, reset=.6, refractory=1.0,
                kind="active", coordinate=1.4, count=1)
    p = dict(id=name, origin_time=0.0, duration=.75, temperature=.8,
             terminal_cost=0.0, cells=[cell], hit_costs=[fee], pair_costs=[],
             resource_weights=[1], resource_initial=used, resource_budget=budget)
    return dict(name=name, problem=p, dual=dual)

cases = [
    one("fee_1e-300_no_penalty", 1e-300, 0.0, budget=1),
    one("fee_1e-300_already_overflow", 1e-300, 1.2, used=2, budget=1),
    one("fee_1e-20_dual_1e-80", 1e-20, 1e-80),
    one("fee_1e-20_dual_1e-40", 1e-20, 1e-40),
    one("zero_fee_dual_1e-40", 0.0, 1e-40),
    one("zero_fee_dual_1e-100", 0.0, 1e-100),
    one("normal_fee_dual_1e-80", .2, 1e-80),
    one("normal_fee_normal_dual", .1, 1.2),
    one("fee_1e-20_normal_dual", 1e-20, 1.2),
]
four = one("four_cell_tiny_coupling", 0.0, 0.0, budget=2)
p = four["problem"]
p["cells"] = [dict(p["cells"][0], coordinate=x, count=n)
              for x, n in zip([.43, .73, 1.13, 1.41], [0, 2, 1, 3])]
p["hit_costs"] = [1e-100, -2e-100, 3e-100, .5e-100]
p["pair_costs"] = [[0, 1, 1e-100], [1, 2, -.3e-100], [2, 3, .1e-100]]
p["resource_weights"] = [1, 2, 0, 4]
cases.append(four)

def scaled_difference(actual, expected):
    if expected == 0:
        return dict(absolute_error=abs(actual), relative_error=None)
    return dict(absolute_error=abs(actual-expected),
                relative_error=abs(actual-expected)/abs(expected))

def variance_integral_extra(p, dual):
    """Independent exact one-event Bernoulli-KL integral.

    D(Q_a||Q_0)=a^2 integral_0^1 s q_(as)(1-q_(as)) ds.
    This positive-integrand expression avoids subtracting the two O(a) terms
    and does not use the candidate's entropy kernel.
    """
    if len(p["cells"]) != 1 or p["resource_initial"] > p["resource_budget"]:
        return None
    if p["resource_budget"] != 0:
        return None
    with mp.workdps(90):
        c = p["cells"][0]
        B = lambda x: reference._mp(reference._binary(x))
        f = reference._first_passage(B(c["beta"]), B(c["diffusion"]),
                                    B(c["coordinate"]), B(p["duration"]))[0]
        temperature = B(p["temperature"])
        hit = mp.exp(-B(p["hit_costs"][0])/temperature)
        q = f*hit/(1-f+f*hit)
        a = B(dual)/temperature
        integral = mp.quad(lambda s: s*q*(1-q)*mp.exp(-a*s)/
                           (1-q+q*mp.exp(-a*s))**2, [0, 1])
        return float(temperature*a*a*integral)

results = []
for item in cases:
    p, dual = item["problem"], item["dual"]
    state = candidate.initial_forest_state(p)
    actual = candidate.evaluate_forest_feedback(p, state, dual)
    expected = reference.enumerate_reference(p, state, dual)
    comparisons = {}
    for key in ("log_h", "unpenalized_log_h", "conditional_risk",
                "conditional_feasible", "penalized_value", "original_policy_value",
                "h_horizon_over_h", "V_horizon", "risk_horizon"):
        comparisons[key] = dict(actual=actual[key], expected=expected[key],
                                **scaled_difference(actual[key], expected[key]))
    for i, (a, e) in enumerate(zip(actual["cells"], expected["cells"])):
        for key in ("u_star", "Z", "V_x", "V_xx", "log_h_x", "h_xx_over_h",
                    "risk_x", "risk_xx"):
            if e[key] is not None:
                comparisons[f"cell_{i}.{key}"] = dict(
                    actual=a[key], expected=e[key], **scaled_difference(a[key], e[key]))
    integral = variance_integral_extra(p, dual)
    extra = None if integral is None else dict(
        actual=actual["constraint_extra_cost"], expected=integral,
        **scaled_difference(actual["constraint_extra_cost"], integral))
    masses = []
    for cell in p["cells"]:
        model = candidate.control.core.ConstantClockModel(
            cell["beta"], cell["diffusion"], 1.0, cell["reset"], cell["refractory"])
        law = candidate.control.core.TransientLaw(
            model, cell["kind"], cell["coordinate"], p["duration"], max_terms=8)
        row = candidate.control.count_probabilities(law)
        exact_mass = sum((Fraction(x) for x in row), Fraction(0))
        masses.append(dict(exact_sum=str(exact_mass),
                           exact_defect=str(exact_mass-1),
                           defect_float=float(exact_mass-1)))
    results.append(dict(
        name=item["name"], inputs=item, precision=actual["counters"]["partition_precision_digits"],
        comparisons=comparisons, constraint_extra_variance_integral=extra,
        passive_mass_defects=masses,
        controlled_marginal_sum_errors=[math.fsum(row)-1 for row in actual["controlled_count_marginals"]],
        reference_precision_warning=(item["name"] == "zero_fee_dual_1e-100")))
# Actual coordinate perturbations use a matching root and time-zero state.
finite_differences = []
for index in (0, 7, 8):
    item = cases[index]
    p, dual = item["problem"], item["dual"]
    h = 1e-4
    minus, plus = copy.deepcopy(p), copy.deepcopy(p)
    minus["cells"][0]["coordinate"] -= h
    plus["cells"][0]["coordinate"] += h
    get = lambda x: candidate.evaluate_forest_feedback(x, candidate.initial_forest_state(x), dual)
    low, center, high = get(minus), get(p), get(plus)
    for field, analytic in [("penalized_value", center["cells"][0]["V_x"]),
                            ("conditional_risk", center["cells"][0]["risk_x"])]:
        fd = (high[field]-low[field])/(2*h)
        finite_differences.append(dict(case=item["name"], field=field, step=h,
                                      derivative=analytic, finite_difference=fd,
                                      **scaled_difference(fd, analytic)))
source_receipt = json.loads((HERE/"SOURCE_SNAPSHOT.json").read_text())
source_now = []
for row in source_receipt["sources"]:
    p = Path(row["path"])
    source_now.append(dict(name=row["name"], frozen_sha256=row["sha256"],
                           current_sha256=hashlib.sha256(p.read_bytes()).hexdigest()))
report = dict(
    schema="hcsn-targeted-tiny-fee-review-v1", formal_panel=False,
    candidate_mutated=False, references_import_candidate=False,
    source_snapshot=source_receipt, source_at_end=source_now,
    independent_reference_sha256=hashlib.sha256(REFERENCE.read_bytes()).hexdigest(),
    cases=results, finite_differences=finite_differences,
)
(HERE/"RESULT.json").write_text(json.dumps(report, indent=2))
summary = []
for row in results:
    errors = [v["relative_error"] for k,v in row["comparisons"].items()
              if v["relative_error"] is not None and not (
                  row["reference_precision_warning"] and k=="original_policy_value")]
    extra = row["constraint_extra_variance_integral"]
    summary.append(dict(case=row["name"], precision=row["precision"],
                        maximum_reference_relative_error=max(errors, default=0),
                        constraint_extra_relative_error=None if extra is None else extra["relative_error"],
                        constraint_extra_actual=None if extra is None else extra["actual"],
                        constraint_extra_expected=None if extra is None else extra["expected"]))
print(json.dumps(dict(cases=summary, finite_differences=finite_differences,
                     source_changed=any(r["frozen_sha256"] != r["current_sha256"] for r in source_now)),
                 indent=2))
