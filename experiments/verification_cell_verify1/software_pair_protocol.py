"""Freeze calibration for an explicitly fixed two-program selection rule.

The original five-program population report is retained unchanged. This module
reads only original development feature rows when fitting its two calibration
maps. The new confirmation generators are not called by freeze().
"""

import argparse
import json
from pathlib import Path
import random
import time

from .model_heads import head_score
from .model_protocol import canonical, digest, file_sha
from .software_readouts import CALIBRATION_CONFIG, fit_calibration
from .software_service import read_pinned, validate_bundle
from .software_tasks import BUILDERS, CONTEXTS, SPLIT_SEEDS


def pair_cases(seed, groups, slot_base, split):
    rng, result = random.Random(seed), []
    for family_index, (family, builder) in enumerate(BUILDERS.items()):
        for group in range(groups):
            task = builder(rng, slot_base+group)
            identifier = f"{split}/{family}/{group}"
            pair = []
            for source in task["sources"][:2]:
                public = dict(schema="hepta.software-view.v1", context=CONTEXTS[family], specification=task["spec"], source=source)
                pair.append(dict(task_id=digest(public), source_group=identifier, split=split, family=family,
                                 public=public, parameters=task["parameters"], inputs=task["inputs"]))
            # Candidate order cannot be the correct-program label. A separate
            # random stream leaves the original parameter-generation RNG intact.
            random.Random(int(digest([seed, family_index, group])[:16], 16)).shuffle(pair)
            result.append(pair)
    return result


def raw_score(bundle, features):
    return sum(head_score(head, features, bundle["base_sha256"]) for head in bundle["heads"])/2


def selected_index(pair, scores):
    return min(range(2), key=lambda index: (scores[index], digest(pair[index]["public"])))


def selector_identity(bundle, checkpoint_sha):
    return dict(schema="hepta.fixed-software-pair-selector.v1", checkpoint_sha256=checkpoint_sha,
        raw_readout_parameter_sha256=[head["parameters_sha256"] for head in bundle["heads"]],
        encoder_identity=bundle["encoder_identity"], source_plan_sha256=bundle["source_plan_sha256"],
        legal_candidate_set="exactly two registered source implementations sharing public context and specification",
        score="arithmetic mean of two frozen goal_error logistic heads, before calibration",
        tie_break="lexicographic SHA256 of canonical public observation",
        decision="minimum raw score, then declared tie break",
        adopted_meta_policy_head_sha256=None,
        authority="no authorization; any changed selector or adopted policy requires a new qualification",
        selector_source_sha256=file_sha(__file__))


def freeze(pilot, checkpoint, checkpoint_sha, output):
    root, out = Path(pilot), Path(output)
    bundle = validate_bundle(read_pinned(checkpoint, checkpoint_sha))
    source_plan = json.loads((root/"plan.json").read_text())
    if source_plan["groups"] != 2 or digest(source_plan) != bundle["source_plan_sha256"]:
        raise ValueError("exact original two-group training source required")
    if source_plan["source_sha256"]["software_tasks.py"] != file_sha(Path(__file__).with_name("software_tasks.py")):
        raise ValueError("original task generator changed")
    rows = [json.loads(line) for line in (root/"development_features.jsonl").read_text().splitlines()]
    if len(rows) != 60 or any(row["split"] != "development" or row["encoder_identity"] != bundle["encoder_identity"] for row in rows):
        raise ValueError("only the original development observations may fit these maps")
    by_id = {row["task_id"]: row for row in rows}
    if len(by_id) != len(rows):
        raise ValueError("duplicate development case")
    pairs = pair_cases(SPLIT_SEEDS["development"], 2, 16, "development")
    all_scores, all_targets, all_groups, chosen_scores, chosen_targets, chosen_groups, records = [], [], [], [], [], [], []
    for pair in pairs:
        original = [by_id[case["task_id"]] for case in pair]
        if any(row["source_group"] != case["source_group"] or row["evidence_sha256"] != digest(case["public"]) for row, case in zip(original, pair)):
            raise ValueError("pair does not refer to the exact original development source")
        scores = [raw_score(bundle, row["features"]) for row in original]
        winner = selected_index(pair, scores)
        targets = [row["target"][0] for row in original]
        all_scores.extend(scores); all_targets.extend(targets); all_groups.extend([pair[0]["source_group"]]*2)
        chosen_scores.append(scores[winner]); chosen_targets.append(targets[winner]); chosen_groups.append(pair[0]["source_group"])
        records.append(dict(source_group=pair[0]["source_group"], task_ids=[case["task_id"] for case in pair],
                            raw_scores=scores, actual_targets=targets, selected_index=winner,
                            source_feature_operations=[row["feature_operation_id"] for row in original],
                            source_outcome_operations=[row["outcome_operation_id"] for row in original]))
    out.mkdir(parents=True, exist_ok=False)
    started, cpu = time.perf_counter_ns(), time.process_time_ns()
    maps = dict(candidate_pair=fit_calibration(all_scores, all_targets, all_groups),
                selected_pair=fit_calibration(chosen_scores, chosen_targets, chosen_groups))
    fit = dict(wall_ns=time.perf_counter_ns()-started, cpu_ns=time.process_time_ns()-cpu,
               feature_forwards=0, head_fits=0, calibration_fits=2, original_development_candidates=len(all_targets),
               original_development_choices=len(chosen_targets), no_confirmation_used=True)
    selector = selector_identity(bundle, checkpoint_sha)
    protocol = dict(schema="hepta.selected-software-calibration-protocol.v1", checkpoint_sha256=checkpoint_sha,
        selector=selector, selector_sha256=digest(selector), calibration_config=CALIBRATION_CONFIG,
        development_source_sha256=file_sha(root/"development_features.jsonl"), calibration=maps,
        calibration_sha256=digest(maps), development_records=records, fitting=fit,
        candidate_pair_prior=(sum(all_targets)+1)/(len(all_targets)+2),
        selected_pair_prior=(sum(chosen_targets)+1)/(len(chosen_targets)+2),
        confirmation_populations=[dict(seed=944701, groups_per_family=10, slot_base=128),
                                  dict(seed=944703, groups_per_family=10, slot_base=160)],
        evidence_units="one pair per source group; six controlled families, not natural software tasks",
        primary="selected_pair calibration on the actually selected program under the exact fixed raw-PRED rule",
        gates=dict(minimum_pairs_per_population=60, minimum_pairs_per_context=20, calibration_bins=10,
                   maximum_ece=0.1, maximum_brier_excess_over_development_selected_prior=0.02,
                   require_both_populations=True, selector_and_checkpoint_exact=True, no_missing_cases=True),
        source_sha256={p.name: file_sha(p) for p in sorted(Path(__file__).parent.glob("*.py"))},
        interpretation="development-selected calibration hypothesis; no result can authorize an altered or adopted selector")
    with (out/"PROTOCOL.json").open("x") as stream:
        stream.write(canonical(protocol)+"\n")
    with (out/"checkpoint.json").open("xb") as stream:
        stream.write(Path(checkpoint).read_bytes())
    print(canonical(dict(protocol_sha256=file_sha(out/"PROTOCOL.json"), selector_sha256=digest(selector),
                         calibration_sha256=digest(maps), fitting=fit)))
    return protocol


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for name in ("pilot", "checkpoint", "checkpoint-sha", "output"):
        parser.add_argument("--"+name, required=True)
    args = parser.parse_args()
    freeze(args.pilot, args.checkpoint, args.checkpoint_sha, args.output)
