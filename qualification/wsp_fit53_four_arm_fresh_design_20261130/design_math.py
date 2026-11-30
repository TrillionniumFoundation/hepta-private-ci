"""Pre-entropy rational bounds and analytic planning; never reads scientific inputs."""
from fractions import Fraction as F
import hashlib
import json
import math
from pathlib import Path
import time


N = 4096
ALPHA = F(1, 160)
DELTA = F.from_float(1e-8)
A = 1 + F(1, 50_000_000_000)
EPS = F(1, 2**52)
DOMAINS = {
    "IID": {"read": .12, "repair": .03, "latency": .025, "duration": .5,
            "B": F(1263, 500)},
    "OOD": {"read": .18, "repair": .05, "latency": .04, "duration": 1.5,
            "B": F(3051, 1000)},
}
RHO = (F(1), F(1, 2), F(1, 4), F(1, 8))
WEIGHTS = (F(1, 2), F(1, 4), F(1, 8), F(1, 8))


def pair(x):
    return {"numerator": str(x.numerator), "denominator": str(x.denominator),
            "display": float(x)}


def bound(domain):
    d = DOMAINS[domain]
    # READ<=3, REPAIR<=READ<=3, and at most six continuing steps.
    nominal = 3*F(d["read"]) + 3*F(d["repair"]) + 6*F(d["latency"])*F(d["duration"])
    # Six products, <=12 charge additions, six recorded-fee subtractions.
    stored_path_fee = nominal + 24*EPS
    dp_error = 9*F(1, 2**50)*sum((A**j for j in range(6)), F())
    paired_bound = A**6*(2 + stored_path_fee) + 2*dp_error + F(1, 2**50)
    if not (nominal < 2 and stored_path_fee < 2 and paired_bound < d["B"]):
        raise ArithmeticError("predeclared uniform difference bound")
    return {"nominal_total_charge": pair(nominal),
            "stored_path_fee_upper": pair(stored_path_fee),
            "exact_terminal_mass_upper": pair(A**6),
            "ordered_F64_value_error_upper": pair(dp_error),
            "paired_F64_difference_upper": pair(paired_bound),
            "declared_B": pair(d["B"]),
            "strict_slack": pair(d["B"]-paired_bound)}


def binomial_cdf_numerator(n, k, p_numerator=1, p_denominator=100):
    """Exact CDF numerator over p_denominator**n; no observed counts."""
    if not (type(n) is int and type(k) is int and 0 <= k <= n
            and 0 < p_numerator < p_denominator):
        raise ValueError("binomial arguments")
    q = p_denominator-p_numerator
    return sum(math.comb(n, j)*p_numerator**j*q**(n-j) for j in range(k+1))


def tail_plan(n=N):
    denominator = 100**n
    k = 0
    while ALPHA.denominator*binomial_cdf_numerator(n, k) < denominator:
        k += 1
    maximum = k-1
    return {"n": n, "population_tail_null": "p >= 1/100",
            "tail_event": "stored F64 paired difference < represented -0.05",
            "largest_rejecting_bad_count": maximum,
            "last_passing_numerator": str(binomial_cdf_numerator(n, maximum)),
            "first_failing_numerator": str(binomial_cdf_numerator(n, k)),
            "common_denominator": str(denominator),
            "exact_comparison": "160 * CDF_numerator < common_denominator",
            "zero_event_upper_display": -math.expm1(math.log(float(ALPHA))/n)}


def normal_cdf(x):
    return .5*math.erfc(-x/math.sqrt(2))


def planning(domain, n, mean, sd):
    """Taylor/CLT illustration for maximum-bet component, not a power guarantee."""
    b = float(DOMAINS[domain]["B"])
    # The rho=1 component has weight 1/2: this sufficient condition is e_max>320.
    log_mean = math.log1p(mean/b) - sd**2/(2*(b+mean)**2) - math.log1p(float(DELTA)/b)
    log_sd = sd/(b+mean)
    z = (n*log_mean-math.log(320))/(math.sqrt(n)*log_sd) if log_sd else math.inf
    mde80 = float(DELTA)+b*math.log(320)/n + sd**2/(2*b) + .8416212335729143*sd/math.sqrt(n)
    return {"domain": domain, "n": n, "hypothetical_mean": mean,
            "hypothetical_sd": sd, "approx_power_max_component_sufficient_only": normal_cdf(z),
            "approx_80pct_MDE": mde80,
            "not_estimated_from_fresh_worlds": True,
            "normal_Taylor_assumption_not_distribution_free_power": True}


def main():
    started = time.process_time()
    # No original model, graph, H, schedule, seed, score, or policy is read.
    result = {
        "schema": "hepta-fit53-four-arm-preentropy-design-math-v1",
        "status": "DRAFT_ARITHMETIC_ONLY",
        "uniform_bounds": {name: bound(name) for name in DOMAINS},
        "mean_test": {"N": N, "delta": pair(DELTA), "alpha": pair(ALPHA),
                      "rhos": [pair(x) for x in RHO], "weights": [pair(x) for x in WEIGHTS],
                      "family_tests": 8, "family_alpha": pair(8*ALPHA)},
        "tail": tail_plan(),
        "planning": [planning(domain, n, mean, sd)
                     for domain in DOMAINS for n in (512, 2048, 3072, 4096)
                     for mean, sd in ((.005, .02), (.003, .02), (.005, .05), (.005, .10))],
        "actual_entropy_draws": 0, "actual_worlds": 0, "actual_model_calls": 0,
        "actual_DP_calls": 0, "actual_head_constructions": 0,
    }
    # Large exact binomial integers are retained in the artifact, not printed to logs.
    result["arithmetic_cpu_before_serialization"] = time.process_time()-started
    raw = (json.dumps(result, sort_keys=True, separators=(",", ":"), allow_nan=False)+"\n").encode()
    output = Path(__file__).with_name("DESIGN_ARITHMETIC.json")
    with output.open("xb") as f:
        f.write(raw)
    print(json.dumps({"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
                      "path": output.name, "N": N,
                      "max_bad_count": result["tail"]["largest_rejecting_bad_count"],
                      "bounds": {k: float(v["B"]) for k,v in DOMAINS.items()},
                      "actual_model_calls": 0, "actual_entropy_draws": 0}))


if __name__ == "__main__":
    import sys
    sys.set_int_max_str_digits(0)
    main()
