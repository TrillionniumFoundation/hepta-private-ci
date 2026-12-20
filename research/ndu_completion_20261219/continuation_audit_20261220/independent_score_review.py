"""New independent replay after local recovery; never emits reference text.

Reads preserved original archives and published reports. No project scorer,
actor, admission function, training code or model is imported or executed.
The earlier unpublished audit script was lost; this is a new implementation.
"""
import argparse
import hashlib
import itertools
import json
import math
import tarfile
from datetime import datetime, timezone
from fractions import Fraction as F
from pathlib import Path

import mpmath as mp

FIELDS = ("legacy_byte_edit_quality", "unicode_character_edit_quality",
          "missing_character_accuracy", "known_character_accuracy")
COSTS = ("call_count", "input_token_count", "output_token_count",
         "generation_call_wall_seconds", "cuda_event_span_milliseconds")
RATES = (F(0), F(1, 256), F(1, 64))


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def original(archive, suffix, identities):
    with tarfile.open(archive) as handle:
        matches = [m for m in handle.getmembers()
                   if m.isfile() and (m.name == suffix or m.name.endswith("/" + suffix))]
        assert len(matches) == 1, "original member identity"
        raw = handle.extractfile(matches[0]).read()
    identities[suffix] = identity(raw)
    return json.loads(raw)


def distance(first, second):
    matrix = [[0] * (len(second) + 1) for _ in range(len(first) + 1)]
    for i in range(len(first) + 1):
        matrix[i][0] = i
    for j in range(len(second) + 1):
        matrix[0][j] = j
    for i, left in enumerate(first, 1):
        for j, right in enumerate(second, 1):
            matrix[i][j] = min(matrix[i - 1][j] + 1, matrix[i][j - 1] + 1,
                               matrix[i - 1][j - 1] + int(left != right))
    return matrix[-1][-1]


def metrics(text, target, damaged):
    assert target.isascii() and len(target) == len(damaged), "input domain"
    known = [i for i, char in enumerate(damaged) if i % 2 == 0 or char.isspace()]
    missing = [i for i in range(len(damaged)) if i not in known]
    assert all(target[i] == damaged[i] for i in known), "known positions"
    fitted = text.ljust(len(damaged), "_")[:len(damaged)]
    actual, expected = text.encode(), target.encode()
    valid = len(actual) <= 63
    return {
        "exact": text == target, "legacy_text_valid": valid,
        "legacy_byte_edit_quality": str(1 - F(distance(actual, expected),
             max(1, len(actual), len(expected))) if valid else F(0)),
        "unicode_character_edit_quality": str(1 - F(distance(text, target),
             max(1, len(text), len(target)))),
        "missing_character_accuracy": str(F(sum(fitted[i] == target[i] for i in missing),
             len(missing)) if missing else F(1)),
        "known_character_accuracy": str(F(sum(fitted[i] == target[i] for i in known),
             len(known)) if known else F(1)),
    }


def number(value):
    value = F(value)
    return mp.mpf(value.numerator) / value.denominator


def review(rows, targets, report, cost_key):
    assert set(rows) == set(report["policies"]), "all policies retained"
    groups = {"all_sealed_test": sorted(targets)}
    for person in sorted({row["participant_id"] for row in targets.values()}):
        groups[person] = sorted(i for i, row in targets.items() if row["participant_id"] == person)
    results, errors = {}, []
    for policy, records in rows.items():
        assert set(records) == set(targets), "all packets retained"
        scores = {i: metrics(row["text"], targets[i]["target_text"], row["damaged"])
                  for i, row in records.items()}
        saved = report["policies"][policy]
        assert {str(i): value for i, value in scores.items()} == saved["quality_by_packet"], policy
        for group, indices in groups.items():
            summary = saved["groups"][group]
            assert summary["packets"] == len(indices)
            assert summary["exact_captions"] == sum(scores[i]["exact"] for i in indices)
            assert summary["legacy_text_valid_count"] == sum(scores[i]["legacy_text_valid"] for i in indices)
            assert summary["selected_refinements"] == sum(records[i]["action"] == "refine" for i in indices)
            for field in FIELDS:
                assert str(sum((F(scores[i][field]) for i in indices), F(0)) / len(indices)) == summary["mean_quality"][field]
            for field in COSTS:
                assert math.isclose(math.fsum(records[i]["cost"][field] for i in indices),
                                    summary[cost_key][field], rel_tol=1e-12, abs_tol=1e-9)
            for rate in RATES:
                ce = -mp.log(mp.fsum(mp.exp(-number(scores[i][FIELDS[0]]) +
                     number(rate) * records[i]["cost"]["output_token_count"])
                     for i in indices) / len(indices))
                error = abs(ce - mp.mpf(summary["empirical_net_ce_rho_1"][str(rate)]))
                assert error <= mp.mpf("5e-19"), "CE displayed rounding"
                errors.append(error)
        results[policy] = scores
    return results, {"policies": len(rows), "packet_metric_vectors": sum(map(len, rows.values())),
        "group_summaries": len(rows) * len(groups), "ce_values": len(errors),
        "max_ce_display_absolute_difference": mp.nstr(max(errors), 30), "passed": True}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--archives", type=Path, required=True)
    parser.add_argument("--scores", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    assert not args.out.exists(), "refuse result overwrite"
    mp.mp.dps = 110
    ids = {}
    online_archive = args.archives / "Hepta_NDU_Online_Original_Execution_20261219.tar.xz"
    critic_archive = args.archives / "Hepta_NDU_Critic_Original_Fit_And_Decisions_20261219.tar.xz"
    cohort_archive = args.archives / "Hepta_NDU_Independent_Cohort_Originals_20261219.tar.xz"
    prefix = "continuation_runtime/generative_online_v1/"
    outputs = original(online_archive, prefix + "OUTPUTS.json", ids)["records"]
    inputs = original(online_archive, prefix + "INPUTS.json", ids)["packets"]
    decisions = original(online_archive, prefix + "DECISIONS.json", ids)["decisions"]
    runs = original(online_archive, prefix + "POLICY_RUNS.json", ids)["policy_runs"]
    offline = original(critic_archive, "actual_decisions_v1/TEST_DECISIONS.json", ids)
    target_rows = original(cohort_archive, "selection/scoring_only/TARGETS_sealed_test.json", ids)["packets"]
    targets = {r["packet_index"]: r for r in target_rows}
    assert set(targets) == set(range(64, 96)) and len(target_rows) == 32
    damaged = {r["packet_index"]: r["damaged_text"] for r in inputs}
    calls = {(r["policy"], r["packet_index"], r["action"]): r for r in outputs}
    ledger = {(r["policy"], r["packet_index"]): r for r in runs}
    assert len(calls) == len(outputs) == 128 and len(ledger) == len(runs) == len(decisions) == 96
    rows = {}
    for decision in decisions:
        policy, i, action = decision["policy"], decision["packet_index"], decision["action"]
        selected = calls[policy, i, action]
        used = [r for key, r in calls.items() if key[:2] == (policy, i)]
        cost = {"call_count": len(used), **{field: sum(r[field] for r in used) for field in COSTS[1:]}}
        run = ledger[policy, i]
        assert cost["call_count"] == run["actual_model_calls"]
        assert cost["input_token_count"] == run["input_tokens"]
        assert cost["output_token_count"] == run["output_tokens"]
        assert action == run["selected_action"]
        assert hashlib.sha256(selected["known_projected"].encode()).hexdigest() == run["selected_output_sha256"]
        for call in used:
            assert hashlib.sha256(call["raw_text"].encode()).hexdigest() == call["raw_text_sha256"]
            assert len(call["output_token_ids"]) == call["output_token_count"]
        rows.setdefault(policy, {})[i] = {"text": selected["known_projected"],
            "damaged": damaged[i], "cost": cost, "action": action}
    offrows = {}
    for policy, data in offline["policies"].items():
        offrows[policy] = {}
        for r in data["rows"]:
            assert hashlib.sha256(r["selected_text"].encode()).hexdigest() == r["selected_text_sha256"]
            offrows[policy][r["packet_index"]] = {"text": r["selected_text"],
                "damaged": r["damaged_text"], "cost": r["trace_cost"], "action": r["selected_action"]}
    online_raw = (args.scores / "online/ONLINE_SCORES.json").read_bytes()
    offline_raw = (args.scores / "OFFLINE_SCORES.json").read_bytes()
    onreport, offreport = json.loads(online_raw), json.loads(offline_raw)
    onmetrics, onsummary = review(rows, targets, onreport, "actual_call_cost_total")
    offmetrics, offsummary = review(offrows, targets, offreport, "trace_cost_total")
    pairs = []
    for first, second in itertools.combinations(sorted(rows), 2):
        pairs.append({"first": first, "second": second, "packets": 32,
            "identical_initial_raw_texts": sum(calls[first, i, "initial"]["raw_text"] == calls[second, i, "initial"]["raw_text"] for i in targets),
            "identical_initial_tokens": sum(calls[first, i, "initial"]["output_token_ids"] == calls[second, i, "initial"]["output_token_ids"] for i in targets),
            "identical_selected_texts": sum(rows[first][i]["text"] == rows[second][i]["text"] for i in targets),
            "identical_quality_vectors": sum(onmetrics[first][i] == onmetrics[second][i] for i in targets),
            "identical_output_token_costs": sum(rows[first][i]["cost"]["output_token_count"] == rows[second][i]["cost"]["output_token_count"] for i in targets)})
    copies = [{"policy": policy, "packets": 32,
        "equal_quality_vectors_to_copy": sum(offmetrics[policy][i] == offmetrics["input_copy"][i] for i in targets),
        "equal_texts_to_copy": sum(offrows[policy][i]["text"] == offrows["input_copy"][i]["text"] for i in targets),
        "more_calls_and_tokens_than_copy": sum(offrows[policy][i]["cost"]["call_count"] > 0 and offrows[policy][i]["cost"]["output_token_count"] > 0 for i in targets)}
        for policy in sorted(offrows) if "known_projected" in policy]
    result = {"schema": "hepta.ndu.recovered-independent-score-review.v2",
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "provenance": "New post-reconnection independent run; earlier unpublished script/result lost. Not first project scoring; prior adaptive branch already scored this same online batch.",
        "method": {"edit_distance": "independent full matrix", "ce": "mpmath 110-digit direct negative log mean exp",
                   "project_scorer_imported": False, "admission_rerun": False,
                   "offline_costs": "frozen trace costs, not independent offline physical ledger admission"},
        "source_identities": ids, "online_report_identity": identity(online_raw),
        "offline_report_identity": identity(offline_raw), "script_identity": identity(Path(__file__).read_bytes()),
        "online": onsummary, "offline": offsummary, "online_pairs": pairs, "offline_copy_comparisons": copies,
        "online_all_test_summaries": {k: v["groups"]["all_sealed_test"] for k, v in onreport["policies"].items()},
        "copy_all_test_summary": offreport["policies"]["input_copy"]["groups"]["all_sealed_test"],
        "reference_or_prediction_text_exported": False, "new_model_calls": 0, "new_training": False}
    args.out.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n")
    print(json.dumps({"passed": True, "online": onsummary, "offline": offsummary,
          "projected_families": len(copies), "all_packet_quality_vectors_equal_copy": all(c["equal_quality_vectors_to_copy"] == 32 for c in copies)}))


if __name__ == "__main__":
    main()
