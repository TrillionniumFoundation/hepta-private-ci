"""Compare original policy semantics with the bounded shared-router API."""
import gzip
import json
from pathlib import Path
import platform
import statistics
import sys
import time

from execute import invoke, save, sha

CONFIGS = [("per_policy", "pooled"), ("grouped", "pooled"),
           ("per_policy", "learned_lazy"), ("grouped", "learned_lazy"),
           ("per_policy", "learned_eager"), ("grouped", "learned_eager")]


def main():
    original, grouped, inputs, primary, output = [Path(path).resolve() for path in sys.argv[1:]]
    output.mkdir(parents=True, exist_ok=False)
    root = Path(__file__).resolve().parent
    binaries = {"per_policy": original, "grouped": grouped}
    reference = {mode: json.loads(gzip.decompress((primary / f"repeat-0-{mode}.stdout.json.gz").read_bytes()))
                 for mode in ("pooled", "learned_lazy", "learned_eager")}
    old_receipts = {mode: json.loads((primary / f"repeat-0-{mode}.receipt.json").read_text()) for mode in reference}
    save(output / "ENVIRONMENT.json", {"platform": platform.platform(), "python": sys.version,
        "binaries": {key: sha(path.read_bytes()) for key, path in binaries.items()},
        "protocol_sha256": sha((root / "SHARED_ROUTER_PROTOCOL.md").read_bytes()),
        "runner_sha256": sha(Path(__file__).read_bytes()), "invoke_source_sha256": sha((root / "execute.py").read_bytes()),
        "frozen_choices_sha256": sha((inputs / "FROZEN_CHOICES.json").read_bytes()),
        "timestamp_unix_ns": time.time_ns(), "measured_repetitions": 5,
        "cpu_isolation": False, "concurrent_team_tasks_possible": True})
    controls = []
    cases = [("poison_unselected", "learned_lazy", None),
             ("poison_unselected", "learned_eager", "OutputRangeViolation"),
             ("poison_selected", "learned_lazy", "OutputRangeViolation"),
             ("wrong_head_digest", "learned_lazy", "ParameterDigestMismatch"),
             ("poison_unselected", "binding_probe_request", "DecisionBinding"),
             ("poison_unselected", "binding_probe_features", "DecisionBinding")]
    for index, (fixture, mode, expected) in enumerate(cases):
        receipt, value = invoke(grouped, inputs / f"{fixture}.json", mode, output, f"control-{index}")
        if expected is None:
            assert receipt["exit"] == 0 and value["rows"][0]["scores_q24"] == [2 * (1 << 24)]
            assert receipt["counters"]["direct_head_attempts"] == 0
            assert receipt["counters"]["policy_decisions_completed"] == 1
        else:
            assert receipt["exit"] != 0 and expected in value["error"], receipt
        if fixture == "wrong_head_digest":
            assert not any(receipt["counters"].values())
        if mode.startswith("binding_probe"):
            assert receipt["counters"]["selected_api_completed"] == 0
        controls.append(receipt)
    save(output / "CONTROLS.json", {"passed": True, "cases": controls})
    observations = []
    for repetition in range(-1, 5):
        order = CONFIGS if repetition < 0 else CONFIGS[repetition:] + CONFIGS[:repetition]
        for variant, mode in order:
            prefix = "warmup" if repetition < 0 else f"repeat-{repetition}"
            receipt, value = invoke(binaries[variant], inputs / "test_request.json", mode, output,
                                    f"{prefix}-{variant}-{mode}")
            assert receipt["exit"] == 0 and value["rows"] == reference[mode]["rows"]
            assert value["shared_router"] == (variant == "grouped")
            assert receipt["journal_sha256"] == old_receipts[mode]["journal_sha256"]
            count = value["counters"]
            for key, expected in reference[mode]["counters"].items():
                if not key.startswith("route_api_"):
                    assert count[key] == expected, (variant, mode, key)
            n = len(value["rows"])
            routes = (1 if variant == "grouped" else 4) * n if mode.startswith("learned_") else 0
            assert count["route_api_attempts"] == count["route_api_completed"] == routes
            assert count["policy_decisions_completed"] == (4 * n if mode.startswith("learned_") else 0)
            receipt.update(variant=variant, repetition=repetition)
            observations.append(receipt)
        print(json.dumps({"repetition": repetition, "rows_and_journals_equal_router_counts_correct": True}), flush=True)
    summary = {"all_rows_match_primary_integer_verified_rows": True, "all_journals_match_primary": True,
               "encoder_child_counts_unchanged": True, "grouped_router_forward_ratio": "1/4",
               "development_adoption_unchanged": "pooled", "observations": observations, "configs": {}}
    for variant, mode in CONFIGS:
        rows = [r for r in observations if r["repetition"] >= 0 and r["variant"] == variant and r["mode"] == mode]
        summary["configs"][f"{variant}/{mode}"] = {
            "wall_ns_median": statistics.median(r["wall_ns"] for r in rows),
            "wall_ns_min": min(r["wall_ns"] for r in rows), "wall_ns_max": max(r["wall_ns"] for r in rows),
            "cpu_seconds_median": statistics.median(r["cpu_user_seconds"] + r["cpu_system_seconds"] for r in rows),
            "route_and_journal_ns_median": statistics.median(r["phase_ns"]["batch_route_and_journal"] for r in rows),
            "counters": rows[0]["counters"], "request_bytes": rows[0]["request_bytes"],
            "reply_bytes_range": [min(r["reply_bytes"] for r in rows), max(r["reply_bytes"] for r in rows)],
            "journal_bytes": rows[0]["journal_bytes"]}
    save(output / "RESULTS.json", summary)
    print(json.dumps({"status": "passed", "configs": summary["configs"]}))


if __name__ == "__main__":
    main()
