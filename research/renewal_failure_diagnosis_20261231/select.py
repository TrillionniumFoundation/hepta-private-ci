"""Select fixed posthoc witnesses from retained scores, without model calls."""
import argparse
from datetime import datetime, timezone
import gzip
import hashlib
import json
from pathlib import Path


PROTOCOL_SHA = "bc68d080305f247e65aa8f72bfb23fc6bdd5fef19b7da4c7c35662cee67c788d"
RECORDS_SHA = "ec38721b4a5d839b7d1118d09ac94b4af108039ec41801085086b859afa1065f"
RESULT_SHA = "2b283407b34b5c3d2916159933ead54a1ccf9ea4efa698da1dcdcd3948553879"
INPUT_KEYS = ("family", "pair", "seed", "mirror", "label", "observations")
FAMILIES = ("static_iid", "markov_iid", "forced_iid", "static_long_shift",
    "markov_high_hazard", "double_switch", "regime_static_to_markov",
    "regime_markov_to_static", "regime_reliability_drop", "regime_multiple")
RULES = (
    ("markov_fast_deficit", "markov_iid", "hcsn_fast", False, False),
    ("regime_predictive_gain_terminal_loss", "regime_static_to_markov", "base", False, True),
    ("high_hazard_overall_deficit", "markov_high_hazard", "base", False, False),
    ("regime_predictive_gain_terminal_repair", "regime_static_to_markov", "base", True, True),
)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def save(path, value):
    with path.open("x", encoding="utf-8") as out:
        json.dump(value, out, indent=2, sort_keys=True, allow_nan=False)
        out.write("\n")


def correct(row, actor):
    return (1 if row["scores"][actor] > 0 else -1) == row["label"]


def run(evidence, frozen, output):
    output.mkdir(parents=True, exist_ok=False)
    assert sha((evidence / "PROTOCOL.json").read_bytes()) == PROTOCOL_SHA
    assert sha((evidence / "RESULT.json").read_bytes()) == RESULT_SHA
    assert sha((evidence / "RECORDS.jsonl.gz").read_bytes()) == RECORDS_SHA
    protocol = json.loads((evidence / "PROTOCOL.json").read_bytes())
    with gzip.open(evidence / "RECORDS.jsonl.gz", "rt") as stream:
        rows = [json.loads(line) for line in stream]
    assert len(rows) == 2560
    bound_inputs = {}
    for family in FAMILIES:
        segment = protocol["inputs"][family]["segments"][0]
        assert (segment["start"], segment["stop"]) == (0, 128)
        path = frozen / segment["file"]
        assert sha(path.read_bytes()) == segment["sha256"]
        with gzip.open(path, "rt") as stream:
            for line in stream:
                row = json.loads(line)
                key = (row["family"], row["pair"], row["mirror"])
                assert key not in bound_inputs
                bound_inputs[key] = row
    assert len(bound_inputs) == 2560
    keys = set()
    for row in rows:
        key = (row["family"], row["pair"], row["mirror"])
        assert key not in keys
        keys.add(key)
        actual = {k:row[k] for k in INPUT_KEYS}
        assert actual == bound_inputs[key]
        assert row["input_sha256"] == sha(canonical(actual))
        assert row["observation_sha256"] == sha(row["observations"].encode())
        assert row["model_ids"] == protocol["model_ids"]
        assert row["runtime_ids"] == protocol["runtime_ids"]
        assert row["base_port_state_matches"] is True
    summary = {}
    for family in FAMILIES:
        group = [row for row in rows if row["family"] == family]
        assert len(group) == 256
        item = dict(records=len(group), correct={a:sum(correct(row,a) for row in group)
            for a in ("base", "renewal", "hcsn_fast")}, comparisons={})
        for comparator in ("base", "hcsn_fast"):
            counts = dict(both_correct=0, candidate_only_correct=0,
                comparator_only_correct=0, both_wrong=0)
            mapping = {(True,True):"both_correct", (True,False):"candidate_only_correct",
                (False,True):"comparator_only_correct", (False,False):"both_wrong"}
            for row in group:
                counts[mapping[correct(row,"renewal"),correct(row,comparator)]] += 1
            counts["net_correct"] = counts["candidate_only_correct"]-counts["comparator_only_correct"]
            item["comparisons"][comparator] = counts
        item["base_nll_improved_but_terminal_lost"] = sum(
            row["prequential_log_loss"]["renewal"] < row["prequential_log_loss"]["base"]
            and correct(row,"base") and not correct(row,"renewal") for row in group)
        item["base_nll_improved_and_terminal_repaired"] = sum(
            row["prequential_log_loss"]["renewal"] < row["prequential_log_loss"]["base"]
            and correct(row,"renewal") and not correct(row,"base") for row in group)
        summary[family] = item
    save(output / "CONTINGENCIES.json", dict(schema="hepta.renewal-posthoc-contingencies.v1",
        records_sha256=RECORDS_SHA, families=summary, new_actor_calls=0, new_scientific_samples=0))
    chosen, rules = [], []
    for name, family, comparator, candidate_correct, lower_loss in RULES:
        eligible = sorted((row for row in rows if row["family"] == family and row["mirror"] == 1
            and correct(row,"renewal") == candidate_correct
            and correct(row,comparator) != candidate_correct
            and (not lower_loss or row["prequential_log_loss"]["renewal"] < row["prequential_log_loss"]["base"])),
            key=lambda row:row["pair"])
        rule = dict(name=name, family=family, comparator=comparator,
            candidate_correct=candidate_correct, require_lower_nll_than_base=lower_loss,
            mirror=1, order="least pair number", eligible=len(eligible), no_replacement_if_empty=True)
        if eligible:
            row = eligible[0]
            chosen.append(row)
            rule.update(selected_pair=row["pair"], input_sha256=row["input_sha256"])
        else:
            rule["selected_pair"] = None
        rules.append(rule)
    assert len({row["input_sha256"] for row in chosen}) == len(chosen) <= 4
    selected = output / "SELECTED_RECORDS.jsonl"
    with selected.open("xb") as out:
        for row in chosen:
            out.write(canonical(row)+b"\n")
    steps = sum(len(row["observations"]) for row in chosen)
    root = Path(__file__).resolve().parents[2]
    sources = {str(path.relative_to(root)):sha(path.read_bytes()) for path in sorted(Path(__file__).parent.glob("*.py"))}
    plan = dict(schema="hepta.renewal-fixed-posthoc-plan.v1",
        frozen_before_replay_utc=datetime.now(timezone.utc).isoformat(),
        role="posthoc mechanism witnesses, not confirmatory or unbiased effect estimates",
        protocol_sha256=PROTOCOL_SHA, records_sha256=RECORDS_SHA, result_sha256=RESULT_SHA,
        candidate_remains_inactive=True, scientifically_failed_look=128,
        selection_rules=rules, selected_records_sha256=sha(selected.read_bytes()),
        source_hashes=sources, scientific_source_hashes=protocol["source_hashes"],
        model_ids=protocol["model_ids"], runtime_ids=protocol["runtime_ids"],
        selected_record_count=len(chosen), maximum_top_level_renewal_steps=steps,
        maximum_embedded_base_steps=steps, maximum_renewal_component_steps=steps,
        maximum_top_level_renewal_forecasts=steps, maximum_additional_base_forecasts=steps,
        maximum_embedded_base_forecasts_total=2*steps,
        maximum_renewal_component_forecasts=steps,
        terminal_model_output_calls=len(chosen),
        diagnostic_state_reads="all retained replay frontiers; pure arithmetic, no extra transition",
        new_independent_samples=0, baseline_replays=0, native_calls=0,
        parameter_searches=0, threshold_changes=0, later_confirmatory_looks_executed=False,
        frozen_candidate_modified=False)
    save(output / "PLAN.json", plan)
    print(json.dumps(plan, sort_keys=True, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--evidence", type=Path, required=True)
    parser.add_argument("--frozen", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    run(args.evidence, args.frozen, args.output)
