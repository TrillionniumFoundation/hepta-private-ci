"""Run frozen native arms; retain every output, journal, counter and failure."""
import gzip
import hashlib
import json
from pathlib import Path
import platform
import resource
import statistics
import subprocess
import sys
import time

MODES = ["pooled", "fixed", "random", "dense_mean", "learned_lazy", "learned_eager"]


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def save(path, value):
    with path.open("x") as stream:
        json.dump(value, stream, sort_keys=True, indent=2, allow_nan=False)
        stream.write("\n")


def invoke(binary, request, mode, output, name):
    journal = output / f"{name}.journal.jsonl"
    before = resource.getrusage(resource.RUSAGE_CHILDREN)
    started = time.perf_counter_ns()
    result = subprocess.run([str(binary), mode, str(request), str(journal)], capture_output=True)
    wall_ns = time.perf_counter_ns() - started
    after = resource.getrusage(resource.RUSAGE_CHILDREN)
    journal_raw = journal.read_bytes() if journal.exists() else b""
    (output / f"{name}.stdout.json.gz").write_bytes(gzip.compress(result.stdout, mtime=0))
    (output / f"{name}.stderr.txt").write_bytes(result.stderr)
    if journal.exists():
        (output / f"{name}.journal.jsonl.gz").write_bytes(gzip.compress(journal_raw, mtime=0))
        journal.unlink()
    value = json.loads(result.stdout)
    receipt = {"name": name, "mode": mode, "exit": result.returncode, "wall_ns": wall_ns,
               "cpu_user_seconds": after.ru_utime - before.ru_utime,
               "cpu_system_seconds": after.ru_stime - before.ru_stime,
               "request_bytes": request.stat().st_size, "reply_bytes": len(result.stdout),
               "stderr_bytes": len(result.stderr), "journal_bytes": len(journal_raw),
               "request_sha256": sha(request.read_bytes()), "reply_sha256": sha(result.stdout),
               "journal_sha256": sha(journal_raw), "counters": value.get("counters"),
               "phase_ns": value.get("phase_ns"), "error": value.get("error"),
               "driver_before_serialization_ns": value.get("driver_before_serialization_ns")}
    save(output / f"{name}.receipt.json", receipt)
    return receipt, value


def main():
    binary, inputs, output = [Path(path).resolve() for path in sys.argv[1:]]
    output.mkdir(parents=True, exist_ok=False)
    save(output / "ENVIRONMENT.json", {"platform": platform.platform(), "python": sys.version,
        "binary_sha256": sha(binary.read_bytes()), "runner_sha256": sha(Path(__file__).read_bytes()),
        "frozen_choices_sha256": sha((inputs / "FROZEN_CHOICES.json").read_bytes()),
        "timestamp_unix_ns": time.time_ns(), "measured_repetitions": 5,
        "model_startup_scope": "Every arm loads and validates the same full artifact; a minimal pooled deployment could do less startup work."})
    controls = []
    cases = [("poison_unselected", "learned_lazy", None),
             ("poison_unselected", "learned_eager", "OutputRangeViolation"),
             ("poison_selected", "learned_lazy", "OutputRangeViolation"),
             ("wrong_head_digest", "learned_lazy", "ParameterDigestMismatch"),
             ("poison_unselected", "binding_probe_request", "DecisionBinding"),
             ("poison_unselected", "binding_probe_features", "DecisionBinding")]
    for index, (fixture, mode, expected) in enumerate(cases):
        receipt, value = invoke(binary, inputs / f"{fixture}.json", mode, output, f"control-{index}")
        if expected is None:
            assert receipt["exit"] == 0 and value["rows"][0]["scores_q24"] == [2 * (1 << 24)], receipt
            assert receipt["counters"]["direct_head_attempts"] == 0
            assert receipt["counters"]["selected_api_completed"] == 1
        else:
            assert receipt["exit"] != 0 and expected in value["error"], receipt
        if fixture == "wrong_head_digest":
            assert not any(receipt["counters"].values()), receipt
        if mode.startswith("binding_probe"):
            assert receipt["counters"]["selected_api_completed"] == 0, receipt
        controls.append(receipt)
    save(output / "CONTROLS.json", {"passed": True, "cases": controls})
    receipts = []
    for repetition in range(-1, 5):
        order = MODES if repetition < 0 else MODES[repetition:] + MODES[:repetition]
        responses = {}
        for mode in order:
            name = f"warmup-{mode}" if repetition < 0 else f"repeat-{repetition}-{mode}"
            receipt, value = invoke(binary, inputs / "test_request.json", mode, output, name)
            assert receipt["exit"] == 0 and value["status"] == "ok", receipt
            responses[mode] = value
            receipt["repetition"] = repetition
            receipts.append(receipt)
        lazy, eager = responses["learned_lazy"], responses["learned_eager"]
        assert lazy["rows"] == eager["rows"], "eager/lazy selected native outputs differ"
        pair = [r for r in receipts if r["repetition"] == repetition and r["mode"].startswith("learned_")]
        assert pair[0]["journal_sha256"] == pair[1]["journal_sha256"], "route journals differ"
        rows = len(lazy["rows"])
        for mode, response in responses.items():
            count = response["counters"]
            assert count["encoder_driver_calls"] == rows
            expected = ((4 * rows, 4 * rows, (16 * rows if mode == "learned_eager" else 0))
                        if mode.startswith("learned_") else (0, 0, (20 if mode == "dense_mean" else 4) * rows))
            observed = tuple(count[key] for key in ("route_api_completed", "selected_api_completed", "direct_head_completed"))
            assert observed == expected, (mode, observed, expected)
        print(json.dumps({"completed_repetition": repetition, "lazy_eager_exact": True}), flush=True)
    summary = {"all_selected_scores_and_action_digests_equal": True, "all_route_journals_equal": True,
               "observations": receipts, "modes": {}}
    for mode in MODES:
        rows = [r for r in receipts if r["repetition"] >= 0 and r["mode"] == mode]
        summary["modes"][mode] = {"wall_ns_median": statistics.median(r["wall_ns"] for r in rows),
            "wall_ns_min": min(r["wall_ns"] for r in rows), "wall_ns_max": max(r["wall_ns"] for r in rows),
            "cpu_seconds_median": statistics.median(r["cpu_user_seconds"] + r["cpu_system_seconds"] for r in rows),
            "counters": rows[0]["counters"], "request_bytes": rows[0]["request_bytes"],
            "reply_bytes_range": [min(r["reply_bytes"] for r in rows), max(r["reply_bytes"] for r in rows)],
            "journal_bytes": rows[0]["journal_bytes"]}
    save(output / "EXECUTION_RESULTS.json", summary)
    print(json.dumps({"status": "passed", "output": str(output), "modes": summary["modes"]}))


if __name__ == "__main__":
    main()
