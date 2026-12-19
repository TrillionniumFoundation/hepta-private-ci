#!/usr/bin/env python3
"""Fixed exact arithmetic witnesses for dynamic entropic target identities.
No exp/log, models, policies, sampling, old solvers, or statistical claims.
"""
import argparse
import hashlib
import json
from fractions import Fraction as F
from pathlib import Path

REPORT_CAP = 32768


def need(condition, label):
    if not condition:
        raise ValueError(label)


def power2(exponent):
    need(type(exponent) is int, "integer exponent")
    return F(2 ** exponent) if exponent >= 0 else F(1, 2 ** (-exponent))


def encoded(value):
    if isinstance(value, F):
        return {"numerator": str(value.numerator), "denominator": str(value.denominator)}
    if isinstance(value, dict):
        return {key: encoded(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [encoded(item) for item in value]
    return value


def discount_reversal():
    good = F(4, 3) ** 8
    wrong = F(8, 5) ** 4
    need(good > 8, "correct local eta prefers risky")
    need(wrong < 8, "constant wrong local eta prefers safe")
    need(4 ** 8 == 65536 and 8 * 3 ** 8 == 52488, "first integers")
    need(8 ** 4 == 4096 and 8 * 5 ** 4 == 5000, "second integers")
    return {"correct_power": good, "wrong_power": wrong, "comparison": F(8),
            "root_eta_over_log2": F(2), "local_eta_over_log2": F(1),
            "discount": F(1, 2), "safe_local_return": F(3, 8)}


def compatible_bank():
    prefixes = ((1, F(1, 2)), (-1, F(1, 2)))
    direct = sum(p * power2(-(r + (-r))) for r, p in prefixes)
    tower = sum(p * power2(-r) * power2(r) for r, p in prefixes)
    stitched = sum(p * q * power2(-(r + s)) for r, p in prefixes
                   for s, q in prefixes)
    need(direct == tower == 1, "same prefix bank tower")
    need(stitched == F(25, 16) and stitched > 1, "collapsed history changes law")
    return {"original_partition": direct, "same_bank_tower": tower,
            "independent_marginal_stitch_partition": stitched,
            "eta_over_log2": F(1), "original_paths": 2, "stitched_paths": 4}


def prompt_aggregation():
    pooled = (power2(0) + power2(-1)) / 2
    need(pooled == F(3, 4), "pooled prompt partition")
    need(pooled ** 2 == F(9, 16) and pooled ** 2 > F(1, 2),
         "pooled CE strictly below mean conditional CE")
    return {"pooled_partition": pooled, "squared_partition": pooled ** 2,
            "mean_conditional_ce": F(1, 2), "eta_over_log2": F(1)}


def potential_shaping():
    rewards = (F(1, 4), F(-1, 8), F(3, 4))
    discounts = (F(1, 2), F(2, 3), F(3, 4))
    phi = (F(1, 5), F(-2, 7), F(3, 11), F(4, 13))
    terminal = F(2, 5)
    levels = [F(1)]
    for delta in discounts:
        levels.append(levels[-1] * delta)
    shaped = tuple(rewards[k] + discounts[k] * phi[k + 1] - phi[k]
                   for k in range(3))
    original = sum(levels[k] * rewards[k] for k in range(3)) + levels[3] * terminal
    revised = sum(levels[k] * shaped[k] for k in range(3)) + levels[3] * (terminal - phi[3])
    need(original == F(43, 80), "original exact path")
    need(revised == original - phi[0] == F(27, 80), "discounted telescoping")
    return {"D": levels, "r": rewards, "delta": discounts, "potential": phi,
            "G": terminal, "shaped_r": shaped, "original": original, "shaped": revised}


def completion_time():
    reward, terminal, gamma = F(-1, 8), F(1), F(1, 2)
    proper = reward + gamma * terminal
    absorbing_D = (F(1), F(1, 2), F(1, 2), F(1, 2))
    absorbing_rewards = (reward, F(0), F(0))
    absorbing = sum(absorbing_D[k] * absorbing_rewards[k] for k in range(3))
    absorbing += absorbing_D[3] * terminal
    delayed = reward + gamma ** 3 * terminal
    need(proper == absorbing == F(3, 8), "completed terminal keeps D_tau")
    need(delayed == 0 and delayed != proper, "extra post-completion discount changes target")
    return {"completion_layer": 1, "padded_horizon": 3, "proper_return": proper,
            "absorbing_D": absorbing_D, "absorbing_rewards": absorbing_rewards,
            "absorbing_return": absorbing, "wrong_delayed_return": delayed}


def physical_vs_lottery():
    outputs = ((F(1), F(0)), (F(0), F(1)))
    fixed = tuple((a + b) / 2 for a, b in outputs)
    adaptive = tuple(max(a, b) for a, b in outputs)
    need(fixed == (F(1, 2), F(1, 2)) and adaptive == (F(1), F(1)),
         "post-output weights change quality target")
    antithetic = ((F(1), F(-1)), (F(-1), F(1)))
    hedged = tuple((a + b) / 2 for a, b in antithetic)
    need(hedged == (F(0), F(0)), "same-noise physical hedge payoffs")
    physical_partition = sum(power2(-r.numerator) / 2 for r in hedged)
    lottery_partition = sum(power2(-r.numerator) / 4 for pair in antithetic for r in pair)
    need(lottery_partition == F(5, 4) > physical_partition, "lottery does not hedge")
    return {"fixed_weight_payoffs": fixed, "post_output_reweighted_payoffs": adaptive,
            "antithetic_asset_payoffs": antithetic, "hedged_payoffs": hedged,
            "hedged_partition": physical_partition, "lottery_partition": lottery_partition,
            "eta_over_log2": F(1)}


def affine_units():
    # Original R in {0,2}, eta=log2; new R'=(R-1)/2, eta'=2log2.
    original = (power2(0) + power2(-2)) / 2
    normalized = (power2(1) + power2(-1)) / 2
    need(original == F(5, 8) and normalized == F(5, 4), "affine partitions")
    need(normalized == 2 * original, "Z_new=exp(eta*b)*Z_old")
    return {"a": F(2), "b": F(1), "eta_over_log2": F(1),
            "new_eta_over_log2": F(2), "old_partition": original,
            "new_partition": normalized, "exact_prefactor": F(2)}


GROUPS = (discount_reversal, compatible_bank, prompt_aggregation,
          potential_shaping, completion_time, physical_vs_lottery, affine_units)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", required=True)
    parser.add_argument("--expected-source-sha256", required=True)
    args = parser.parse_args()
    expected = args.expected_source_sha256
    need(len(expected) == 64 and all(c in "0123456789abcdef" for c in expected),
         "canonical source SHA256")
    source = Path(__file__).resolve()
    before = hashlib.sha256(source.read_bytes()).hexdigest()
    need(before == expected, "source identity before")
    out = Path(args.out)
    out.mkdir(parents=False, exist_ok=False)
    report = {"schema": "dynamic-entropic-identities.v1", "passed": False,
              "source_before": before, "groups": [], "new_policy_evaluations": 0,
              "transcendental_evaluations": 0, "candidate_accepted": False,
              "production_authority": False}
    status = 1
    try:
        for group in GROUPS:
            report["groups"].append({"name": group.__name__, "passed": True,
                                     "exact": group()})
        report["source_after"] = hashlib.sha256(source.read_bytes()).hexdigest()
        need(report["source_after"] == before, "source identity after")
        need(len(report["groups"]) == 7, "fixed group count")
        report["passed"] = True
        status = 0
    except Exception as exc:
        report["failure"] = {"type": type(exc).__name__, "message": str(exc)[:2048]}
    raw = (json.dumps(encoded(report), sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    need(len(raw) <= REPORT_CAP, "report cap")
    with (out / "checks.json").open("xb") as handle:
        handle.write(raw)
    print(json.dumps({"passed": report["passed"], "completed_groups": len(report["groups"]),
                      "report_bytes": len(raw)}, sort_keys=True))
    return status


if __name__ == "__main__":
    raise SystemExit(main())
