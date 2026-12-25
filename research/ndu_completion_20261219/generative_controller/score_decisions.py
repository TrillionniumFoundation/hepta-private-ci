"""Score already-frozen decisions; all quality outcomes remain development results."""
import argparse
from decimal import Decimal, localcontext
from fractions import Fraction as F
from pathlib import Path

from freeze_decisions import COSTS, HERE, need, read, sha, write

RATES = (F(0), F(1, 1000), F(1, 100), F(1, 10))
GROUPS = {"all_development": range(16), "historical_eval": range(8), "historical_train": range(8, 16)}


def distance(first, second):
    row = list(range(len(second)+1))
    for i, a in enumerate(first, 1):
        following = [i]
        for j, b in enumerate(second, 1):
            following.append(min(following[-1]+1, row[j]+1, row[j-1]+(a != b)))
        row = following
    return row[-1]


def text_metrics(candidate, target, damaged):
    need(target.isascii() and len(target) == len(damaged), "target/input domain")
    known = {i for i, c in enumerate(damaged) if i % 2 == 0 or c.isspace()}
    need(all(target[i] == damaged[i] for i in known), "known input differs from target")
    missing = set(range(len(damaged)))-known
    fitted = (candidate+"_"*len(damaged))[:len(damaged)]
    encoded, expected = candidate.encode("utf-8"), target.encode("utf-8")
    legacy_valid = len(encoded) <= 63
    legacy = 1-F(distance(encoded, expected), max(1, len(encoded), len(expected))) if legacy_valid else F(0)
    return {"exact": candidate == target, "legacy_text_valid": legacy_valid,
            "legacy_byte_edit_quality": str(legacy),
            "unicode_character_edit_quality": str(1-F(distance(candidate, target), max(1, len(candidate), len(target)))),
            "missing_character_accuracy": str(F(sum(fitted[i] == target[i] for i in missing), len(missing)) if missing else F(1)),
            "known_character_accuracy": str(F(sum(fitted[i] == target[i] for i in known), len(known)) if known else F(1))}


def decimal(value):
    if isinstance(value, F):
        return Decimal(value.numerator)/Decimal(value.denominator)
    return Decimal(str(value))


def ce(qualities, costs, rate):
    # 80-digit arithmetic is a numerical evaluation, not an outward-rounded bound.
    with localcontext() as ctx:
        ctx.prec = 80
        rewards = [decimal(q)-decimal(rate)*decimal(c) for q, c in zip(qualities, costs)]
        anchor = min(rewards)
        result = anchor-(sum((-(r-anchor)).exp() for r in rewards)/len(rewards)).ln()
        return format(result, ".18g")


def summary(rows, metrics, indices, numeric):
    selected = [rows[i] for i in indices]
    quality = [metrics[i] for i in indices]
    costs = [r["trace_cost"]["generation_call_wall_seconds"] for r in selected]
    legacy = [F(q["legacy_byte_edit_quality"]) for q in quality]
    means = {k: str(sum(F(q[k]) for q in quality)/len(quality)) for k in
             ("legacy_byte_edit_quality", "unicode_character_edit_quality", "missing_character_accuracy", "known_character_accuracy")}
    utility_sets = {"text_only_legacy": legacy}
    for arm, bank in numeric.items():
        joint = []
        for index, text_q in zip(indices, legacy):
            qs = [text_q]+bank[index]
            joint.append(sum(qs)/8+min(qs)/2)
        utility_sets["joint/"+arm] = joint
    return {"packets": len(selected), "exact_captions": sum(q["exact"] for q in quality),
            "legacy_valid_count": sum(q["legacy_text_valid"] for q in quality), "mean_quality": means,
            "selected_refinements": sum(r["selected_action"] == "refine" for r in selected),
            "trace_cost_total": {k: sum(r["trace_cost"][k] for r in selected) for k in ("call_count",)+COSTS},
            "empirical_ce_rho_1": {name: {str(rate): ce(qs, costs, rate) for rate in RATES}
                                   for name, qs in utility_sets.items()}}


def evaluate(decisions, targets, numeric=None):
    need(decisions.get("development_only") is True and decisions.get("reference_targets_read") is False, "selection scope")
    target_map = {p["packet_index"]: p["target_text"] for p in targets["packets"]}
    need(len(targets["packets"]) == 16 and set(target_map) == set(range(16)), "target coverage")
    numeric = numeric or {}
    for arm, mapping in numeric.items():
        need(set(mapping) == set(range(16)) and all(len(row) == 3 for row in mapping.values()), "numeric comparator coverage: "+arm)
        need(all(F(0) <= q <= F(1) for row in mapping.values() for q in row), "numeric quality range")
    policies = {}
    for name, rows in decisions["policies"].items():
        need([r["packet_index"] for r in rows] == list(range(16)), "decision order")
        for row in rows:
            need(sha(row["selected_text"].encode()) == row["selected_text_sha256"], "selected payload identity")
        metrics = [text_metrics(r["selected_text"], target_map[r["packet_index"]], r["damaged_text"]) for r in rows]
        policies[name] = {"quality_by_packet": metrics,
                          "groups": {group: summary(rows, metrics, list(indices), numeric) for group, indices in GROUPS.items()}}
    return {"schema": "hepta.ndu.frozen-prefix-development-scores.v1", "development_only": True,
            "policies": policies, "actual_batch": decisions["actual_batch"], "rho": "1",
            "wall_seconds_to_utility_rates": [str(r) for r in RATES],
            "ce_arithmetic": "80 decimal digits, displayed to 18 significant digits; no strict rounding enclosure",
            "trace_cost_is_actual_online_policy_execution": False,
            "conditional_transition_law_estimated": False, "controller_critic_fitted": False,
            "winner_selected": False, "joint_numeric_comparators": sorted(numeric),
            "legacy_joint_text_contract": "UTF-8 byte normalized edit, quality zero above 63 bytes",
            "separate_text_diagnostic": "Unicode codepoint normalized edit",
            "full_run_overhead_reported_separately": True}


def main():
    parser = argparse.ArgumentParser()
    for name in ("decisions", "fixed", "targets", "out"):
        parser.add_argument("--"+name, required=True, type=Path)
    parser.add_argument("--numeric-qualities", type=Path)
    args = parser.parse_args()
    decisions, decisions_id = read(args.decisions)
    fixed, fixed_id = read(args.fixed)
    need(fixed["decisions_sha256"] == decisions_id["sha256"] and fixed["reference_targets_read"] is False, "selection not fixed")
    need(fixed["packet_count"] == 16 and fixed["policy_count"] == len(decisions["policies"]), "selection coverage marker")
    need(decisions["spec_sha256"] == sha((HERE/"SPEC.json").read_bytes()), "scoring spec changed after selection")
    # This is the first target read. The selection command has no target argument.
    targets, targets_id = read(args.targets)
    numeric, numeric_id = {}, None
    if args.numeric_qualities:
        supplied, numeric_id = read(args.numeric_qualities)
        numeric = {arm: {int(i): [F(value) for value in row] for i, row in entries.items()}
                   for arm, entries in supplied["arms"].items()}
    result = evaluate(decisions, targets, numeric)
    result["input_artifacts"] = {"decisions": decisions_id, "fixed": fixed_id, "targets": targets_id, "numeric_qualities": numeric_id}
    result["scorer_source_sha256"] = sha(Path(__file__).read_bytes())
    result["targets_read_after_decision_identity_checked"] = True
    need(not args.out.exists(), "refuse overwriting a scoring result")
    write(args.out, result)


if __name__ == "__main__":
    main()
