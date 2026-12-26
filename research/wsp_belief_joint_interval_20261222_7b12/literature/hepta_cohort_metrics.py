"""Paired WSP diagnostics with cohorts fixed by the frozen base policy.

This module evaluates supplied outcomes; it neither edits weights nor infers
that a quality gain occurred. NDU must be the evaluator's unconditional utility,
including its predeclared penalty for invalid episodes. Missing observations
must not be replaced with zero. Every input row has equal estimand weight; block
IDs determine the dependence/resampling unit, not equal-block weighting. Supply
one complete episode/world outcome per row for equal episode/world weighting.
See REPRODUCTION_PROTOCOL.md for the contract.

The optional binary format/content identity is from Ding et al., arXiv
2612.25872v1. The utility cohort split and blocked uncertainty are an independent
Hepta adaptation. The upstream MIT sources are preserved under third_party/.
"""

import argparse
import json
import math
import random
from collections import defaultdict
from pathlib import Path
from typing import Any, Iterable, Mapping


def _finite(value: Any, label: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{label} must be a finite number")
    value = float(value)
    if not math.isfinite(value):
        raise ValueError(f"{label} must be finite")
    return value


def _identifier(value: Any, label: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{label} must be a nonempty string")
    return value


def _outcome(raw: Mapping[str, Any], label: str) -> dict[str, Any]:
    if not isinstance(raw, Mapping):
        raise ValueError(f"{label} must be an outcome object")
    valid = raw.get("valid")
    if type(valid) is not bool:
        raise ValueError(f"{label}.valid must be a Boolean")
    out = {"valid": valid, "ndu": _finite(raw.get("ndu"), f"{label}.ndu")}
    has_strict = "strict_success" in raw
    has_lenient = "lenient_success" in raw
    if has_strict != has_lenient:
        raise ValueError(f"{label}: strict_success and lenient_success must be supplied together")
    if has_strict:
        strict, lenient = raw["strict_success"], raw["lenient_success"]
        if type(strict) is not bool or type(lenient) is not bool:
            raise ValueError(f"{label}: success values must be Booleans")
        if strict != (valid and lenient):
            raise ValueError(f"{label}: FCS requires strict_success == valid AND lenient_success")
        out.update(strict_success=strict, lenient_success=lenient)
    return out


def _paired_rows(rows: Iterable[Mapping[str, Any]]) -> list[dict[str, Any]]:
    clean, seen, fcs_modes = [], set(), set()
    for index, raw in enumerate(rows):
        if not isinstance(raw, Mapping):
            raise ValueError(f"row {index} must be an object")
        sid = _identifier(raw.get("sample_id"), f"row {index}.sample_id")
        if sid in seen:
            raise ValueError(f"duplicate sample_id: {sid}")
        seen.add(sid)
        block = _identifier(raw.get("block_id"), f"{sid}.block_id")
        base = _outcome(raw.get("base"), f"{sid}.base")
        candidate = _outcome(raw.get("candidate"), f"{sid}.candidate")
        fcs_modes.update(("strict_success" in base, "strict_success" in candidate))
        delta = _finite(candidate["ndu"] - base["ndu"], f"{sid}.delta_ndu")
        clean.append({"sample_id": sid, "block_id": block, "base": base,
                      "candidate": candidate, "delta_ndu": delta})
    if not clean:
        raise ValueError("evaluation has no paired samples")
    if len(fcs_modes) != 1:
        raise ValueError("binary FCS outcomes must be supplied for every model and sample or none")
    return sorted(clean, key=lambda row: row["sample_id"])


def join_runs(base_rows: Iterable[Mapping[str, Any]],
              candidate_rows: Iterable[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """Join by sample identity, rejecting duplicates, missing IDs and block drift.

    Each unpaired record has sample_id, block_id, and outcome. Matching by array
    position is deliberately unsupported.
    """
    maps = []
    for name, rows in (("base", base_rows), ("candidate", candidate_rows)):
        found = {}
        for row in rows:
            sid = _identifier(row.get("sample_id"), f"{name}.sample_id")
            if sid in found:
                raise ValueError(f"duplicate {name} sample_id: {sid}")
            found[sid] = row
        maps.append(found)
    base, candidate = maps
    if set(base) != set(candidate):
        raise ValueError("base and candidate cover different samples")
    joined = []
    for sid in sorted(base):
        block = _identifier(base[sid].get("block_id"), f"{sid}.block_id")
        if block != candidate[sid].get("block_id"):
            raise ValueError(f"block identity differs for {sid}")
        joined.append({"sample_id": sid, "block_id": block,
                       "base": base[sid].get("outcome"),
                       "candidate": candidate[sid].get("outcome")})
    return _paired_rows(joined)


def exact_mcnemar(gained: int, lost: int) -> float:
    """Exact two-sided test; caller must justify independence of pairs."""
    if type(gained) is not int or type(lost) is not int or min(gained, lost) < 0:
        raise ValueError("discordant counts must be nonnegative integers")
    n = gained + lost
    if n == 0:
        return 1.0
    numerator = sum(math.comb(n, k) for k in range(min(gained, lost) + 1))
    return min(1.0, 2 * (numerator / (1 << n)))


def _quantile(values: list[float], p: float) -> float:
    position = p * (len(values) - 1)
    left = int(position)
    fraction = position - left
    if left == len(values) - 1:
        return values[left]
    return values[left] * (1 - fraction) + values[left + 1] * fraction


def _paired_stats(values: list[float], blocks: list[str], *,
                  bootstrap_draws: int, seed: int,
                  population_blocks: list[str] | None = None) -> dict[str, Any]:
    if not values:
        return {"n": 0, "n_blocks": 0,
                "n_resampling_blocks": len(set(population_blocks or blocks)),
                "mean": None, "ci95": None, "uncertainty_status": "empty_cohort"}
    if len(values) != len(blocks):
        raise ValueError("value/block length mismatch")
    grouped: dict[str, list[float]] = defaultdict(list)
    for value, block in zip(values, blocks):
        grouped[block].append(value)
    all_blocks = sorted(set(population_blocks if population_blocks is not None else blocks))
    if not set(grouped).issubset(all_blocks):
        raise ValueError("cohort blocks are outside the frozen full panel")
    observed_blocks = len(grouped)
    groups = [(math.fsum(grouped.get(key, [])), len(grouped.get(key, []))) for key in all_blocks]
    estimate = math.fsum(values) / len(values)
    out = {"n": len(values), "n_blocks": observed_blocks,
           "n_resampling_blocks": len(groups), "mean": estimate,
           "ci95": None, "uncertainty_status": "not_estimated"}
    if observed_blocks < 2:
        out["uncertainty_status"] = "fewer_than_two_independent_blocks"
        return out
    if bootstrap_draws == 0:
        out["uncertainty_status"] = "bootstrap_disabled"
        return out
    rng = random.Random(seed)
    sampled = []
    zero_cohort_draws = 0
    for _ in range(bootstrap_draws):
        selected = [groups[rng.randrange(len(groups))] for _ in groups]
        count = sum(x[1] for x in selected)
        if count == 0:
            zero_cohort_draws += 1
        else:
            sampled.append(math.fsum(x[0] for x in selected) / count)
    out["zero_cohort_bootstrap_draws"] = zero_cohort_draws
    if zero_cohort_draws:
        out["uncertainty_status"] = "undefined_sparse_cohort_bootstrap_no_interval"
        return out
    sampled.sort()
    out["ci95"] = [_quantile(sampled, 0.025), _quantile(sampled, 0.975)]
    out["uncertainty_status"] = "paired_cluster_percentile_bootstrap"
    out["few_blocks"] = observed_blocks < 8
    return out


def _ndu(rows: list[dict[str, Any]], *, draws: int, seed: int,
         population_blocks: list[str]) -> dict[str, Any]:
    result = _paired_stats([r["delta_ndu"] for r in rows],
                           [r["block_id"] for r in rows],
                           bootstrap_draws=draws, seed=seed,
                           population_blocks=population_blocks)
    result["base_mean"] = math.fsum(r["base"]["ndu"] for r in rows) / len(rows) if rows else None
    result["candidate_mean"] = math.fsum(r["candidate"]["ndu"] for r in rows) / len(rows) if rows else None
    return result


def _binary_fcs(rows: list[dict[str, Any]], *, draws: int, seed: int) -> dict[str, Any]:
    n = len(rows)
    rates = {}
    for name in ("base", "candidate"):
        strict = sum(r[name]["strict_success"] for r in rows)
        lenient = sum(r[name]["lenient_success"] for r in rows)
        unparsed = sum(not r[name]["valid"] and r[name]["lenient_success"] for r in rows)
        if strict != lenient - unparsed:
            raise ValueError("FCS identity failed")
        rates[name] = {"strict": strict / n, "lenient": lenient / n,
                       "correct_but_invalid": unparsed / n}
    strict_gain = rates["candidate"]["strict"] - rates["base"]["strict"]
    content_gain = rates["candidate"]["lenient"] - rates["base"]["lenient"]
    accounted = rates["base"]["correct_but_invalid"] - rates["candidate"]["correct_but_invalid"]
    eligible = [r for r in rows if r["base"]["valid"]]
    gained = sum(not r["base"]["strict_success"] and r["candidate"]["strict_success"] for r in eligible)
    lost = sum(r["base"]["strict_success"] and not r["candidate"]["strict_success"] for r in eligible)
    stats = _paired_stats([100 * (int(r["candidate"]["strict_success"]) -
                                int(r["base"]["strict_success"])) for r in eligible],
                          [r["block_id"] for r in eligible], bootstrap_draws=draws, seed=seed,
                          population_blocks=[r["block_id"] for r in rows])
    independent = len({r["block_id"] for r in eligible}) == len(eligible)
    stats.update(gained=gained, lost=lost,
                 exact_mcnemar_p=exact_mcnemar(gained, lost) if eligible and independent else None,
                 exact_test_status=("independent_pairs" if eligible and independent else
                                    "empty_cohort" if not eligible else "dependent_pairs_use_blocks"))
    became_strict = became_incorrect = newly_unparsed_correct = 0
    for r in rows:
        base_u = not r["base"]["valid"] and r["base"]["lenient_success"]
        cand_u = not r["candidate"]["valid"] and r["candidate"]["lenient_success"]
        became_strict += bool(base_u and r["candidate"]["strict_success"])
        became_incorrect += bool(base_u and not r["candidate"]["lenient_success"])
        newly_unparsed_correct += bool(not base_u and cand_u)
    return {"base": rates["base"], "candidate": rates["candidate"],
            "strict_gain_pp": 100 * strict_gain,
            "lenient_gain_pp": 100 * content_gain,
            "recoverable_accounting_term_pp": 100 * accounted,
            "identity_residual_pp": 100 * (strict_gain - content_gain - accounted),
            "accounting_flows": {"correct_but_invalid_became_strict": became_strict,
                                  "correct_but_invalid_became_incorrect": became_incorrect,
                                  "new_correct_but_invalid": newly_unparsed_correct},
            "fixed_base_valid_strict_change_pp": stats,
            "interpretation": "Accounting identity; lenient grading is not an oracle of latent reasoning."}


def compare_paired(rows: Iterable[Mapping[str, Any]], *, bootstrap_draws: int = 2000,
                   seed: int = 20261222) -> dict[str, Any]:
    if type(bootstrap_draws) is not int or bootstrap_draws < 0 or bootstrap_draws == 1:
        raise ValueError("bootstrap_draws must be 0 or an integer at least 2")
    if type(seed) is not int:
        raise ValueError("seed must be an integer")
    data = _paired_rows(rows)
    valid = [r for r in data if r["base"]["valid"]]
    invalid = [r for r in data if not r["base"]["valid"]]
    population_blocks = [r["block_id"] for r in data]
    full = _ndu(data, draws=bootstrap_draws, seed=seed, population_blocks=population_blocks)
    good = _ndu(valid, draws=bootstrap_draws, seed=seed, population_blocks=population_blocks)
    bad = _ndu(invalid, draws=bootstrap_draws, seed=seed, population_blocks=population_blocks)
    n = len(data)
    contribution_valid = math.fsum(r["delta_ndu"] for r in valid) / n
    contribution_invalid = math.fsum(r["delta_ndu"] for r in invalid) / n
    transitions = {f"base_{a}_candidate_{b}": sum(int(r["base"]["valid"]) == a and
                    int(r["candidate"]["valid"]) == b for r in data)
                   for a in (0, 1) for b in (0, 1)}
    block_sizes: dict[str, int] = defaultdict(int)
    for row in data:
        block_sizes[row["block_id"]] += 1
    report = {"schema": "hepta.wsp.fixed_base_cohort.v1", "n": n,
              "estimand": {"name": "equally_weighted_input_row_mean",
                           "row_weight": 1 / n,
                           "block_weight_rule": "row_count_in_block / total_rows",
                           "block_sizes": dict(sorted(block_sizes.items())),
                           "equal_block_weighting": len(set(block_sizes.values())) == 1,
                           "instruction": "Use one complete world/episode utility per row for equal world/episode weight. Block IDs control dependence only."},
              "cohort_rule": "frozen baseline validity, before observing candidate results",
              "ndu_policy": "unconditional evaluator utility; invalid outcomes remain in the denominator",
              "global_ndu": full, "base_valid_ndu": good, "base_invalid_ndu": bad,
              "ndu_decomposition": {"base_valid_weight": len(valid) / n,
                                    "base_valid_contribution": contribution_valid,
                                    "base_invalid_contribution": contribution_invalid,
                                    "identity_residual": full["mean"] - contribution_valid - contribution_invalid},
              "validity_transitions": transitions,
              "bootstrap": {"draws": bootstrap_draws, "seed": seed,
                            "assumption": "block IDs identify independent exchangeable episodes or predeclared time blocks; split different domains/laws before inference",
                            "sampling_rule": "uniformly resample all frozen full-panel blocks, then ratio of selected delta sums to selected row counts",
                            "cohort_rule": "use identical full-panel block draws, preserving blocks with zero cohort rows",
                            "interval_scope": "uncertainty across supplied blocks; not numerical error of exact world PMFs"},
              "promotion_decision": "not_made_by_diagnostic"}
    if "strict_success" in data[0]["base"]:
        report["fcs"] = _binary_fcs(data, draws=bootstrap_draws, seed=seed + 3)
    return report


def _read_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("paired_jsonl", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--bootstrap-draws", type=int, default=2000)
    parser.add_argument("--seed", type=int, default=20261222)
    args = parser.parse_args()
    report = compare_paired(_read_jsonl(args.paired_jsonl), bootstrap_draws=args.bootstrap_draws, seed=args.seed)
    report["input"] = str(args.paired_jsonl.resolve())
    args.output.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(json.dumps({"n": report["n"], "delta_ndu": report["global_ndu"]["mean"],
                      "base_valid_delta_ndu": report["base_valid_ndu"]["mean"],
                      "output": str(args.output)}))


if __name__ == "__main__":
    main()
