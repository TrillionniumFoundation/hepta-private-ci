"""Exact rational enclosures for observed v1 failures; zero inverse solves."""
from decimal import Decimal, localcontext, ROUND_FLOOR, ROUND_CEILING
from fractions import Fraction as F
from math import isqrt
from pathlib import Path
import hashlib
import json


def label(x):
    return {"numerator": str(x.numerator), "denominator": str(x.denominator)}


def endpoint(x, upward):
    with localcontext() as context:
        context.prec = 60
        context.rounding = ROUND_CEILING if upward else ROUND_FLOOR
        return str(Decimal(x.numerator) / Decimal(x.denominator))


def interval(lo, hi):
    assert lo <= hi
    return {"lower": label(lo), "upper": label(hi),
            "decimal_lower": endpoint(lo, False), "decimal_upper": endpoint(hi, True)}


def main():
    root = Path(__file__).parent
    raw_input = (root / "V1_COUNTEREXAMPLES.json").read_bytes()
    observed = json.loads(raw_input)
    n = 128
    partial = sum((F(1, 3**(2*k+1))/(2*k+1) for k in range(n)), F(0))
    log2_low = 2*partial
    log2_high = log2_low + 2*F(1, 3**(2*n+1))/((2*n+1)*(1-F(1, 9)))
    eps, exp_upper = F(1, 2**80), F(1, 2**200)
    large = []
    for row in observed["large_profile_examples"]["rows"]:
        coefficient, rhs = F(2**row["L_power"]), F(row["rhs"])
        alpha_lo, alpha_hi = rhs+coefficient*log2_low, rhs+coefficient*log2_high
        assert alpha_hi < -100 and coefficient*exp_upper < eps
        u_lo, u_hi = alpha_lo-eps, alpha_hi
        d_upper = 1+2*coefficient*exp_upper
        z_lo, z_hi = -u_hi/d_upper, -u_lo
        returned, returned_z = F(row["out"]["value"]), F(row["out"]["jvp"])
        assert returned <= -100
        residual_lo, residual_hi = returned-alpha_hi, returned-alpha_lo+coefficient*exp_upper
        assert not u_lo <= returned <= u_hi
        assert not z_lo <= returned_z <= z_hi
        assert not residual_lo <= 0 <= residual_hi
        large.append({"L_power": row["L_power"], "rhs_exact": label(rhs),
            "value_enclosure": interval(u_lo, u_hi), "rho_jvp_enclosure": interval(z_lo, z_hi),
            "returned_real_residual_enclosure": interval(residual_lo, residual_hi),
            "returned_value_excluded": True, "returned_jvp_excluded": True,
            "proof_conditions": {"alpha_upper_below_minus100": True,
                "L_times_2_power_minus200_below_2_power_minus80": True},
            "proof": "ln2 uses the positive atanh(1/3) series with a geometric tail. For u<=-100, 0<log1p(exp(2u))<2^-200. H is strictly increasing with D>=1. These bracket the root and d(rho)=-u/D without an inverse solve."})
    t = F(1, 2**2000)
    mean, variance = -F(1, 2**1000)/(1+t), 1/(1+t)**2
    radicand, grid = 1+variance, 2**256
    q = isqrt((radicand.numerator*grid**2)//radicand.denominator)
    s_lo, s_hi = F(q, grid), F(q+1, grid)
    assert s_lo*s_lo <= radicand <= s_hi*s_hi
    risk_lo, risk_hi = variance/(s_hi+1), variance/(s_lo+1)
    value_lo, value_hi = (mean-risk_hi)/2, (mean-risk_lo)/2
    jvp_lo, jvp_hi = -risk_hi/2, -risk_lo/2
    assert value_hi < 0 and jvp_hi < 0
    report = {"schema": "hepta.unscaled-jvp-v1.exact-rational-counterexample-bounds.v1",
        "source_record_sha256": hashlib.sha256(raw_input).hexdigest(),
        "inverse_solves": 0, "model_calls": 0, "ln2_series_terms": n,
        "ln2_enclosure": interval(log2_low, log2_high), "large_profile": large,
        "underflow": {"exact_mean": label(mean), "exact_variance": label(variance),
            "sqrt_grid_bits": 256, "value_enclosure": interval(value_lo, value_hi),
            "beta_jvp_enclosure": interval(jvp_lo, jvp_hi),
            "returned_zero_value_and_jvp_excluded": True,
            "proof": "For a=2^1000,b=2^-1000, p_small=2^-2000/(1+2^-2000) and variance=1/(1+2^-2000)^2. Integer-square-root bounds enclose sqrt(1+variance); lambda=0 gives exact linear inverse (mean-risk)/2."},
        "all_observed_erroneous_returns_excluded": True}
    raw = (json.dumps(report, indent=2, sort_keys=True, allow_nan=False)+"\n").encode()
    with (root/"RIGOROUS_BOUNDS.json").open("xb") as stream:
        stream.write(raw)
    print(json.dumps({"passed": True, "inverse_solves": 0, "models": 0,
        "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
        "value_enclosures": [[r["value_enclosure"]["decimal_lower"],r["value_enclosure"]["decimal_upper"]] for r in large],
        "underflow_value_interval": [report["underflow"]["value_enclosure"]["decimal_lower"],report["underflow"]["value_enclosure"]["decimal_upper"]]}, indent=2))


if __name__ == "__main__":
    main()
