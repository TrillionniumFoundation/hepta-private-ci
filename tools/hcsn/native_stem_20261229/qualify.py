"""Compare complete native trajectories across independent process restarts."""

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import platform
import random
import resource
import subprocess
import sys
import time

from .cli import REQUEST_SCHEMA
from .state import NativeSession, digest, encoded, parse_json, publish_new, read_regular


ROOT = Path(__file__).resolve().parents[3]


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def qualify(output):
    started = time.perf_counter()
    output = Path(output).resolve()
    output.mkdir(parents=True, exist_ok=False)
    (output / "requests").mkdir()
    (output / "runs").mkdir()
    runs, checks = [], []
    with NativeSession(session_id="profile-read", branch_id="main") as seed:
        profile, binding = seed._profile, seed.inspect()["kernel_binding"]
    low, high = profile["boundary_low_q24"], profile["boundary_high_q24"]
    middle, q24 = (low + high) // 2, 2**24
    rng = random.Random(20261229)
    scenarios = [
        ("zero", [0, 0, middle], [[0, middle]] * 256),
        ("sweep", [0, 0, low],
         [[((tick % 33) - 16) * q24 // 8, low + (high-low) * tick // 255]
          for tick in range(256)]),
        ("switching", [3*q24, -q24//10, high],
         [[3*q24//2 if (tick//24) % 2 else -q24,
           high if (tick//40) % 2 else low] for tick in range(256)]),
        ("random", [-3*q24, q24//5, middle],
         [[rng.randint(-3*q24//2, 3*q24//2), rng.randint(low, high)]
          for _ in range(512)]),
    ]

    def run(name, request):
        request_path = output / "requests" / (name + ".json")
        publish_new(request_path, encoded(dict(schema=REQUEST_SCHEMA, **request)))
        destination = output / "runs" / name
        before = resource.getrusage(resource.RUSAGE_CHILDREN)
        began = time.perf_counter()
        completed = subprocess.run(
            [sys.executable, "-B", "-m", "tools.hcsn.native_stem_20261229.cli",
             "--request", str(request_path), "--output", str(destination)],
            cwd=ROOT, capture_output=True, timeout=45)
        elapsed = time.perf_counter() - began
        after = resource.getrusage(resource.RUSAGE_CHILDREN)
        require(completed.returncode == 0,
                name + " worker failed: " + completed.stderr.decode("utf-8", errors="replace"))
        receipt_raw = read_regular(destination / "RECEIPT.json")
        receipt = parse_json(receipt_raw)
        trace_raw = read_regular(destination / "TRACE.json", 4*1024*1024)
        trace = parse_json(trace_raw)
        checkpoint_raw = read_regular(destination / "CHECKPOINT.json")
        checkpoint = parse_json(checkpoint_raw)
        require(receipt["success"] is True and
                receipt["trace_sha256"] == digest(trace_raw) and
                receipt["checkpoint"]["checkpoint_sha256"] == digest(checkpoint_raw) and
                receipt["kernel_binding"] == binding,
                name + " receipt identity differs")
        require(receipt["committed_steps"] == receipt["native_calls"] == len(request["controls"])
                == len(trace["outputs"]) and trace["controls"] == request["controls"],
                name + " workload incomplete")
        require(trace["final_checkpoint"] == receipt["checkpoint"] and
                checkpoint["next_event_index"] == trace["start_next_event_index"] + len(trace["outputs"]),
                name + " checkpoint cursor differs")
        if trace["outputs"]:
            require(checkpoint["last_output_words"] == trace["outputs"][-1] and
                    checkpoint["state_words"] == trace["outputs"][-1][:3],
                    name + " final native state differs")
        require(json.loads(completed.stdout) == receipt, name + " terminal receipt differs")
        runs.append(dict(name=name, return_code=completed.returncode,
                         native_calls=receipt["native_calls"],
                         wall_seconds_including_process_and_terminal_fsync=elapsed,
                         child_user_cpu_seconds=after.ru_utime-before.ru_utime,
                         child_system_cpu_seconds=after.ru_stime-before.ru_stime,
                         receipt_sha256=digest(receipt_raw),
                         trace_sha256=digest(trace_raw), checkpoint=receipt["checkpoint"],
                         stderr=completed.stderr.decode("utf-8", errors="replace")))
        return dict(reference=receipt["checkpoint"], checkpoint=destination / "CHECKPOINT.json",
                    trace=trace, checkpoint_bytes=checkpoint_raw)

    for scenario, initial, controls in scenarios:
        new_request = dict(operation="new", session_id="native-state-"+scenario,
                           branch_id="main", initial_words=initial)
        baseline = run(scenario + "_uninterrupted", dict(new_request, controls=controls))
        parts, prefix = [], None
        restored_points = [0, 1, 73, 192, len(controls)]
        previous = None
        for start, end in zip(restored_points, restored_points[1:]):
            if previous is None:
                request = dict(new_request, controls=controls[start:end])
            else:
                request = dict(operation="resume", checkpoint=str(previous["checkpoint"]),
                               reference=previous["reference"], controls=controls[start:end])
            previous = run(scenario + "_segment_" + str(start) + "_" + str(end), request)
            parts.extend(previous["trace"]["outputs"])
            if end == 73:
                prefix = previous
        require(parts == baseline["trace"]["outputs"], scenario + " restarted full trajectory differs")
        require(previous["checkpoint_bytes"] == baseline["checkpoint_bytes"],
                scenario + " restarted final checkpoint differs")
        fork = run(scenario + "_fork_same", dict(operation="fork", branch_id="same-controls",
                   checkpoint=str(prefix["checkpoint"]), reference=prefix["reference"], controls=controls[73:]))
        require(fork["trace"]["outputs"] == baseline["trace"]["outputs"][73:],
                scenario + " identical-input fork differs")
        require(prefix["checkpoint"].read_bytes() == prefix["checkpoint_bytes"],
                scenario + " ancestor checkpoint mutated")
        checks.append(dict(scenario=scenario, events=len(controls), checkpoint_events=restored_points[1:-1],
                           restarted_full_trajectory_equal=True, final_checkpoint_bytes_equal=True,
                           fork_equal_for_same_controls=True, ancestor_checkpoint_unchanged=True))
        if scenario == "random":
            altered = [[-drive, low+high-target] for drive, target in controls[73:]]
            changed = run(scenario + "_fork_changed", dict(operation="fork", branch_id="changed-controls",
                          checkpoint=str(prefix["checkpoint"]), reference=prefix["reference"], controls=altered))
            independently_changed = run(scenario + "_changed_from_initial",
                                        dict(new_request, controls=controls[:73]+altered))
            require(changed["trace"]["outputs"] == independently_changed["trace"]["outputs"][73:],
                    "changed-input fork differs from independent complete native replay")
            require(changed["trace"]["outputs"] != baseline["trace"]["outputs"][73:],
                    "changed-input fork did not diverge")
            checks[-1].update(changed_fork_matches_independent_native_replay=True,
                              changed_fork_differs_from_original=True)

    source_paths = [
        "tools/hcsn/native_stem_20261229/state.py",
        "tools/hcsn/native_stem_20261229/cli.py",
        "tools/hcsn/native_stem_20261229/qualify.py",
        "tools/hcsn/native_stem_20261229/test_state.py",
        "tools/hcsn/foundation_20261227/hia_phase_operator.py",
        "tools/hcsn/foundation_20261227/hia_phase/profile.json",
        "tools/hcsn/foundation_20261227/hia_phase/field_table.u64le.base64",
        "research/hcsn_foundation_20261227/hia_phase/phase_step.so.base64",
    ]
    sources = [dict(path=relative, bytes=(ROOT/relative).stat().st_size,
                    sha256=digest((ROOT/relative).read_bytes())) for relative in source_paths]
    publish_new(output / "SOURCE_MANIFEST.json", encoded(sources))
    publish_new(output / "RUNS.json", encoded(runs))
    report = dict(schema="hepta.hcsn.hia-phase.local-state-qualification.v1",
                  observed_at=datetime.now(timezone.utc).isoformat(), passed=True,
                  python=platform.python_version(), platform=platform.platform(),
                  scenarios=checks, independent_worker_processes=len(runs),
                  native_calls=sum(row["native_calls"] for row in runs),
                  total_worker_wall_seconds=sum(row["wall_seconds_including_process_and_terminal_fsync"] for row in runs),
                  total_child_cpu_seconds=sum(row["child_user_cpu_seconds"]+row["child_system_cpu_seconds"] for row in runs),
                  qualification_seconds_before_report_publish=time.perf_counter()-started,
                  kernel_binding=binding, source_manifest_sha256=digest(encoded(sources)),
                  monetary_cost=None, monetary_cost_reason="local host billing unavailable; no cloud allocation",
                  full_foundation_model_native=False, production_owner_authority=False,
                  independent_native_refinement_proved=False,
                  new_uniform_numeric_error_bound_proved=False,
                  runtime_slot_changed=False,
                  scope="finite exact native continuation/replay, not a new physical-correctness proof")
    publish_new(output / "RESULT.json", encoded(report))
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(qualify(args.output), indent=2))


if __name__ == "__main__":
    main()
