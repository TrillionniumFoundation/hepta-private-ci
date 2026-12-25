"""Read only completed worker records; no inference, numerical oracle or scoring."""
from collections import Counter
from contextlib import ExitStack
import gzip
import hashlib
import json
from pathlib import Path
import traceback

from common import CONFIGS, COUNT, WARMUP, finish, identity, read_json, require


def semantic(value):
    if isinstance(value, dict):
        return {key: semantic(item) for key, item in value.items() if key != "implementation"}
    if isinstance(value, list):
        return [semantic(item) for item in value]
    return value


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, allow_nan=False, separators=(",", ":")).encode()).hexdigest()


def behavior(record):
    result = {key: record[key] for key in
        ("token", "route", "image_f64_le_hex", "macs", "forced_stop", "draws", "initial_rng", "final_rng")}
    result["decisions"] = [{key: row[key] for key in
        ("features_f64_le_hex", "used_before", "spent_before", "legal", "action", "actual_actor_macs", "spent_after")}
        for row in record["decisions"]]
    return result


def next_record(stream, phase, index, seed, config):
    first, second = stream.readline(), stream.readline()
    require(first and second, "Both attempt and return must exist")
    attempt, returned = json.loads(first), json.loads(second)
    expected = dict(phase=phase, index=index, input_id=1000000 + index)
    require(attempt["kind"] == "attempt" and returned["kind"] == "return"
            and all(attempt[k] == returned[k] == v for k, v in expected.items())
            and attempt["seed"] == seed and attempt["config"] == config, "Exact request ordering")
    record = returned["record"]
    require(record["seed"] == seed and record["input_id"] == expected["input_id"]
            and record["implementation"]["config"] == config
            and type(record["macs"]) is int and 0 < record["macs"] <= 18000
            and all(type(returned[k]) is int and returned[k] >= 0 for k in ("wall_ns", "cpu_ns")),
            "Saved returned identity, physical budget and clocks")
    return returned


def compare_group(roots, seed, round_index, previous, output):
    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    record = dict(schema="hepta.raw96.wholepath.comparison.v1", seed=seed, round=round_index,
        primary_pair=["guarded_NumPy", "guarded_HIA_fused"], inference_executed=False,
        targets_read=False, no_round_discarded=True)
    counts, sums, secondary, code = Counter(), {name: Counter() for name in CONFIGS}, Counter(), 1
    try:
        require(set(roots) == set(CONFIGS), "All five closed workers before a comparison")
        bindings = {config: {name: identity(Path(root) / name) for name in ("MANIFEST.json", "RESULT.json")}
                    for config, root in roots.items()}
        summaries = {}
        for config, root in roots.items():
            owned = read_json(Path(root) / "RESULT.json")
            require(owned["passed"] is True and owned["actual_popen_wait_return"] == 0
                    and owned["output_complete"] is True, "Actual independently closed worker")
            row = read_json(Path(root) / "inner/RESULT.json")
            require(row["passed"] is True and row["exit_code"] == 0 and row["formal_paths"] == COUNT
                    and row["warmup_paths"] == WARMUP and row["seed"] == seed
                    and row["round"] == round_index and row["config"] == config, "Fixed complete worker inventory")
            summaries[config] = row
        record["worker_bindings"] = bindings
        pairs = (("legacy_F64_softmax", "F64_direct_logits"), ("legacy_F64_softmax", "guarded_HIA_fused"),
                 ("F64_direct_logits", "guarded_HIA_fused"), ("static_T", "guarded_HIA_fused"))
        with gzip.open(output / "differences.jsonl.gz", "xt", encoding="utf-8") as differences:
            def emit(value):
                differences.write(json.dumps(value, sort_keys=True, allow_nan=False) + "\n")
            for phase, size in (("warmup", WARMUP), ("formal", COUNT)):
                with ExitStack() as stack:
                    streams = {name: stack.enter_context(gzip.open(Path(root) / "inner" / (phase + ".jsonl.gz"), "rt"))
                               for name, root in roots.items()}
                    for index in range(size):
                        rows = {name: next_record(stream, phase, index, seed, name) for name, stream in streams.items()}
                        normalized = {name: semantic(row["record"]) for name, row in rows.items()}
                        counts[phase + "_primary_pairs"] += 1
                        if normalized["guarded_NumPy"] != normalized["guarded_HIA_fused"]:
                            counts["primary_mismatches"] += 1
                            emit(dict(kind="primary_semantic_mismatch", phase=phase, input_id=1000000 + index,
                                records={name: rows[name]["record"] for name in CONFIGS[3:]}))
                        for name, row in rows.items():
                            key = f"{seed}:{name}:{row['input_id']}"
                            observed = digest(normalized[name])
                            if key in previous:
                                counts["repeated_path_comparisons"] += 1
                                if previous[key] != observed:
                                    counts["repeatability_mismatches"] += 1
                                    emit(dict(kind="repeatability_mismatch", phase=phase, config=name,
                                        input_id=row["input_id"], round_zero_digest=previous[key], actual_digest=observed))
                            else:
                                require(round_index == 0, "All later rounds must already have a fixed first-round reference")
                                previous[key] = observed
                            if phase == "formal":
                                sums[name].update(wall_ns=row["wall_ns"], cpu_ns=row["cpu_ns"], macs=row["record"]["macs"])
                        for left, right in pairs:
                            a, b = behavior(rows[left]["record"]), behavior(rows[right]["record"])
                            changed = [key for key in a if a[key] != b[key]]
                            if changed:
                                secondary[phase + "::" + left + "::" + right] += 1
                                emit(dict(kind="secondary_behavior_difference", phase=phase, input_id=1000000 + index,
                                          pair=[left, right], fields=changed))
                    require(all(stream.readline() == "" for stream in streams.values()), "No unreported trace rows")
        for name, row in summaries.items():
            require(sums[name]["wall_ns"] == row["formal_window_wall_ns"]["sum"]
                    and sums[name]["cpu_ns"] == row["formal_window_cpu_ns"]["sum"]
                    and sums[name]["macs"] == row["actual_formal_macs"], "Trace clocks and fees match worker summaries")
            require({key: identity(Path(roots[name]) / key) for key in bindings[name]} == bindings[name],
                    "Closed worker manifest/result unchanged during comparison")
        numpy_sum, hia_sum = sums["guarded_NumPy"], sums["guarded_HIA_fused"]
        require(min(numpy_sum["wall_ns"], hia_sum["wall_ns"], numpy_sum["cpu_ns"], hia_sum["cpu_ns"]) > 0,
                "Observed positive aggregate windows")
        record["primary_aggregate_ratios"] = dict(numpy_over_hia_wall=numpy_sum["wall_ns"] / hia_sum["wall_ns"],
            numpy_over_hia_cpu=numpy_sum["cpu_ns"] / hia_sum["cpu_ns"],
            hia_wall_change_percent=100 * (hia_sum["wall_ns"] / numpy_sum["wall_ns"] - 1))
        code = int(bool(counts["primary_mismatches"] or counts["repeatability_mismatches"]))
    except BaseException:
        record["failure"] = traceback.format_exc()
    record.update(passed=code == 0, exit_code=code, counts=dict(counts),
                  secondary_behavior_differences=dict(secondary), formal_sums={k: dict(v) for k, v in sums.items()})
    finish(output, record)
    return record
