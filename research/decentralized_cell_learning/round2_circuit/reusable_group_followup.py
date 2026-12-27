"""Predeclared repeated-group cost study; all previous raw evidence is retained."""
import gzip
import json
import math
from pathlib import Path
import platform
import statistics
import sys
import time

from execute import invoke, save, sha

SIZES = [1, 16, 256, 2318]
CONFIGS = [("one_shot", "pooled"), ("reusable", "pooled"),
           ("one_shot", "learned_lazy"), ("reusable", "learned_lazy"),
           ("one_shot", "learned_eager"), ("reusable", "learned_eager")]


def distribution(values):
    return {"median": statistics.median(values), "min": min(values), "max": max(values)}


def main():
    one_shot, reusable, inputs, primary, output = [Path(path).resolve() for path in sys.argv[1:]]
    output.mkdir(parents=True, exist_ok=False)
    prefix_dir = output / "prefix_inputs"
    prefix_dir.mkdir()
    root = Path(__file__).resolve().parent
    binaries = {"one_shot": one_shot, "reusable": reusable}
    original_request = json.loads((inputs / "test_request.json").read_text())
    assert len(original_request["queries"]) == SIZES[-1]
    reference = {mode: json.loads(gzip.decompress((primary / f"repeat-0-{mode}.stdout.json.gz").read_bytes()))
                 for mode in ("pooled", "learned_lazy", "learned_eager")}
    primary_journal = gzip.decompress((primary / "repeat-0-learned_lazy.journal.jsonl.gz").read_bytes())
    journal_lines = primary_journal.splitlines(keepends=True)
    blocks = len(reference["learned_lazy"]["rows"][0]["action_digests"])
    assert blocks == 4 and len(journal_lines) == blocks * SIZES[-1]
    requests = {}
    for size in SIZES:
        if size == SIZES[-1]:
            requests[size] = inputs / "test_request.json"
        else:
            path = prefix_dir / f"prefix-{size}.json"
            save(path, dict(original_request, queries=original_request["queries"][:size]))
            requests[size] = path
    save(output / "ENVIRONMENT.json", {"platform": platform.platform(), "python": sys.version,
        "binaries": {key: sha(path.read_bytes()) for key, path in binaries.items()},
        "protocol_sha256": sha((root / "reusable_group/PROTOCOL.md").read_bytes()),
        "runner_sha256": sha(Path(__file__).read_bytes()), "invoke_source_sha256": sha((root / "execute.py").read_bytes()),
        "frozen_choices_sha256": sha((inputs / "FROZEN_CHOICES.json").read_bytes()),
        "request_prefix_sha256": {str(size): sha(path.read_bytes()) for size, path in requests.items()},
        "timestamp_unix_ns": time.time_ns(), "measured_repetitions": 5,
        "prefix_sizes": SIZES, "cpu_isolation": False, "compiler_scheduled_concurrently": False,
        "timer_overhead_included_in_both_variants": True, "constructor_in_process_wall_and_cpu": True})
    cases = [("poison_unselected", "learned_lazy", None),
             ("poison_unselected", "learned_eager", "OutputRangeViolation"),
             ("poison_selected", "learned_lazy", "OutputRangeViolation"),
             ("wrong_head_digest", "learned_lazy", "ParameterDigestMismatch"),
             ("poison_unselected", "binding_probe_request", "DecisionBinding"),
             ("poison_unselected", "binding_probe_features", "DecisionBinding")]
    controls = []
    for index, (fixture, mode, expected) in enumerate(cases):
        receipt, value = invoke(reusable, inputs / f"{fixture}.json", mode, output, f"control-{index}")
        if expected is None:
            assert receipt["exit"] == 0 and value["rows"][0]["scores_q24"] == [2 * (1 << 24)]
            assert receipt["counters"]["direct_head_attempts"] == 0
            assert receipt["counters"]["policy_decisions_completed"] == 1
        else:
            assert receipt["exit"] != 0 and expected in value["error"], receipt
        if fixture == "wrong_head_digest":
            assert not any(receipt["counters"].values())
        else:
            assert receipt["counters"]["group_constructor_completed"] == 1
        if mode.startswith("binding_probe"):
            assert receipt["counters"]["selected_api_completed"] == 0
        receipt["route_measurement_ns"] = value["route_measurement_ns"]
        controls.append(receipt)
    save(output / "CONTROLS.json", {"passed": True, "cases": controls})
    observations = []
    for size in SIZES:
        expected_journal = sha(b"".join(journal_lines[:blocks * size]))
        for repetition in range(-1, 5):
            order = CONFIGS if repetition < 0 else CONFIGS[repetition:] + CONFIGS[:repetition]
            for variant, mode in order:
                prefix = "warmup" if repetition < 0 else f"repeat-{repetition}"
                receipt, value = invoke(binaries[variant], requests[size], mode, output,
                                        f"n-{size}-{prefix}-{variant}-{mode}")
                assert receipt["exit"] == 0 and value["rows"] == reference[mode]["rows"][:size]
                assert value["shared_router"] is True and value["reusable_group"] == (variant == "reusable")
                learned = mode.startswith("learned_")
                assert receipt["journal_sha256"] == (expected_journal if learned else sha(b""))
                count = value["counters"]
                expected_counts = {"encoder_driver_calls": size,
                    "route_api_attempts": size if learned else 0, "route_api_completed": size if learned else 0,
                    "policy_decisions_completed": blocks * size if learned else 0,
                    "selected_api_attempts": blocks * size if learned else 0,
                    "selected_api_completed": blocks * size if learned else 0,
                    "direct_head_attempts": (16 if mode == "learned_eager" else 0) * size if learned else 4 * size,
                    "direct_head_completed": (16 if mode == "learned_eager" else 0) * size if learned else 4 * size,
                    "group_constructor_attempts": int(learned and variant == "reusable"),
                    "group_constructor_completed": int(learned and variant == "reusable")}
                assert count == expected_counts, (variant, mode, size, count)
                timing = value["route_measurement_ns"]
                assert (timing["group_constructor"] > 0) == (learned and variant == "reusable")
                assert (timing["route_api_total"] > 0) == learned
                receipt.update(variant=variant, repetition=repetition, queries=size, route_measurement_ns=timing)
                observations.append(receipt)
            print(json.dumps({"queries": size, "repetition": repetition,
                              "rows_journals_counters_verified": True}), flush=True)
    summary = {"all_rows_match_primary_integer_verified_prefixes": True,
               "all_journals_match_primary_prefix_bytes": True, "models_and_choices_unchanged": True,
               "native_router_encoder_child_counts_unchanged": True,
               "development_adoption_unchanged": "pooled", "observations": observations,
               "configs": {}, "primary_route_break_even": {}}
    for size in SIZES:
        for variant, mode in CONFIGS:
            rows = [r for r in observations if r["queries"] == size and r["repetition"] >= 0
                    and r["variant"] == variant and r["mode"] == mode]
            summary["configs"][f"{size}/{variant}/{mode}"] = {
                "wall_ns": distribution([r["wall_ns"] for r in rows]),
                "cpu_seconds": distribution([r["cpu_user_seconds"] + r["cpu_system_seconds"] for r in rows]),
                "constructor_ns": distribution([r["route_measurement_ns"]["group_constructor"] for r in rows]),
                "route_api_ns_per_query": distribution([r["route_measurement_ns"]["route_api_total"] / size for r in rows]),
                "counters": rows[0]["counters"], "request_bytes": rows[0]["request_bytes"],
                "reply_bytes_range": [min(r["reply_bytes"] for r in rows), max(r["reply_bytes"] for r in rows)],
                "journal_bytes": rows[0]["journal_bytes"]}
    for mode in ("learned_lazy", "learned_eager"):
        old = summary["configs"][f"2318/one_shot/{mode}"]
        new = summary["configs"][f"2318/reusable/{mode}"]
        delta = old["route_api_ns_per_query"]["median"] - new["route_api_ns_per_query"]["median"]
        summary["primary_route_break_even"][mode] = {
            "median_route_ns_saved_per_query": delta,
            "median_constructor_ns": new["constructor_ns"]["median"],
            "conditional_queries_to_amortize_constructor": math.floor(new["constructor_ns"]["median"] / delta) + 1 if delta > 0 else None,
            "interpretation": "conditional timing estimate, not guaranteed service speedup" if delta > 0 else "no measured break-even"}
    save(output / "RESULTS.json", summary)
    print(json.dumps({"status": "passed", "benchmark_processes": len(observations),
                      "controls": len(controls), "primary_route_break_even": summary["primary_route_break_even"]}))


if __name__ == "__main__":
    main()
