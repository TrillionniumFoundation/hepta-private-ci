#!/usr/bin/env python3
"""Independent direct-integer, closed-form and checkpoint checks of the 40-event emitter."""
import argparse
import stat
from sharp_support import arguments, run
CASE = "sharp-b2-sync-40"


def worker(args, p):
    p.need(p.HEX40.fullmatch(args.expected_revision) is not None, "complete lowercase revision required")
    p.need(p.HEX64.fullmatch(args.expected_executable_sha256) is not None, "lowercase executable SHA required")
    root, F, S = args.traces, p.F, 2 * p.F + 1
    p.need(stat.S_ISDIR(root.lstat().st_mode), "non-symlink directory required")
    names = {CASE + ".jsonl", "MANIFEST.json"}
    p.same({path.name for path in root.iterdir()}, names, "exact sharpness files")
    manifest_raw = p.read_regular(root / "MANIFEST.json", 65536)
    raw = p.read_regular(root / (CASE + ".jsonl"), (1 << 20) - 65536)
    manifest = p.decode(manifest_raw, "manifest")
    expected_manifest = {"schema": "hepta.temporal-feedback.tau1.sharp-b2.manifest.v1",
        "status": "trace_emitted_not_independently_checked", "scenario": CASE, "events": 40, "rows": 41,
        "coordinates": 7, "trajectories": 2, "width_per_kernel": 1, "tau_micros": 1, "initial_time": 1,
        "mode": 0, "B": 1, "D": 0, "b_q24": 2, "F_q61_per_q24": str(F), "H_drive_q24": p.H,
        "S_sharp_q61": str(S), "initial_kernel_calls": 14, "event_kernel_calls": 560,
        "actual_kernel_calls": 574, "max_total_output_bytes": 1 << 20,
        "compiled_source_revision": args.expected_revision, "executable_sha256": args.expected_executable_sha256,
        "file": {"name": CASE + ".jsonl", "bytes": len(raw), "sha256": p.sha(raw).hex()}}
    p.same(manifest, expected_manifest, "complete manifest")
    p.need(raw.endswith(b"\n") and len(raw) + len(manifest_raw) <= 1 << 20, "newline/output budget")
    lines = raw.split(b"\n")[:-1]
    p.need(len(lines) == 41 and all(0 < len(line) <= 128 * 1024 for line in lines), "exact complete rows")
    history, checkpoints, recurrences, milestone_calls = [], 0, 0, 0
    for n, line in enumerate(lines):
        row = p.decode(line, f"state {n}")
        if n == 0:
            state = p.parse_state(row["state"], 41, "initial")
            expected = {"type": "initial", "schema": "hepta.temporal-feedback.tau1.sharp-b2.trace.v1",
                "scenario": CASE, "initial_time": 1, "events": 40, "fairness_B": 1, "maximum_delay": 0,
                "schedule": "sync", "mode": 0, "b_q24": 2, "initial_drives_q24": [[4] * 7, [0] * 7],
                "config_digest": [config.hex() for config in p.CONFIGS]}
            p.object_keys(row, set(expected) | {"state"}, "initial keys")
            drives, previous = [[4] * 7, [0] * 7], None
        else:
            state, previous = p.parse_state(row["after"], 41, f"state {n}"), history[-1]
            reads = [[p.trunc0(previous[track][(node + 1) % 7].value, F) for node in range(7)] for track in range(2)]
            drives = [[min(p.H, max(-p.H, p.trunc0(read, 2) + 2)) for read in track] for track in reads]
            dt = [[n + 1 - cell.time for cell in track] for track in previous]
            p.same(dt, [[1] * 7, [1] * 7], "actual own dt")
            expected = {"type": "event", "event": n - 1, "clock": n + 1, "mode": 0,
                "selected": list(range(7)), "source_index": [(i + 1) % 7 for i in range(7)],
                "history_index": [n - 1] * 7, "requested_delay_all": [0] * 7, "effective_delay": [0] * 7,
                "external_b_all_q24": [2] * 7, "read_q24": reads, "drive_q24": drives,
                "local_dt": dt, "clipped": [[False] * 7, [False] * 7]}
            p.object_keys(row, set(expected) | {"after"}, f"event {n - 1} keys")
        p.same({key: row[key] for key in expected}, expected, f"state {n} inputs")
        for track in range(2):
            closed = 4 * F if track == 0 else 2 * F - ((1 << (38 - n)) if n <= 38 else 1)
            for node in range(7):
                drive = drives[track][node]
                old_digest = "0" * 64 if previous is None else previous[track][node].digest
                if previous is None:
                    value = F * drive
                else:
                    value = p.trunc0(previous[track][node].value + F * drive, 2)
                    p.same(previous[track][node].sequence + 1, n + 1, "continued sequence")
                    recurrences += 1
                p.same(value, closed, "direct recurrence vs independent closed form")
                digest = p.checkpoint_digest(CASE, track, node, n + 1, n + 1, drive, value, old_digest)
                p.same(state[track][node], p.Cell(value, n + 1, n + 1, digest), f"state {n} checkpoint {track}/{node}")
                checkpoints += 1
                milestone_calls += int(n in (38, 39, 40))
        history.append(state)
    p.same((checkpoints, recurrences, milestone_calls), (574, 560, 42), "complete call representation")
    p.same(p.errors(history[37]), [2 * F + 2] * 7, "state 37 before plateau")
    for n in (38, 39, 40):
        p.same(p.errors(history[n]), [S] * 7, f"state {n} numerical plateau with continuing metadata")
    # Rebase only the mathematical comparison; the recorded runtime stays at time/sequence 39 onward.
    C, initial_excess = 2 * F, p.errors(history[38])[0] - 2 * F
    gap = 4 * p.errors(history[39])[0] - (4 * C + 3 * initial_excess)
    p.same((initial_excess, gap), (1, 1), "finite reachable counterexample to smaller center")
    p.same(p.read_regular(root / "MANIFEST.json", 65536), manifest_raw, "manifest unchanged")
    p.same({path.name for path in root.iterdir()}, names, "final file set")
    return {"status": "accepted_sharp_b2_functional_checks", "manifest_sha256": p.sha(manifest_raw).hex(),
        "raw_sha256": p.sha(raw).hex(), "raw_bytes": len(raw), "rows_checked": 41,
        "expected_revision": args.expected_revision, "expected_executable_sha256": args.expected_executable_sha256,
        "checkpoint_digest_checks": checkpoints, "closed_form_checks": checkpoints,
        "ordinary_step_formula_checks": recurrences, "steps_38_39_40_kernel_calls_represented": milestone_calls,
        "emitter_kernel_calls_represented": 574, "clipped_updates": 0, "manifest_unchanged": True,
        "initial_errors_q61": [str(x) for x in p.errors(history[0])],
        "final_errors_q61": [str(x) for x in p.errors(history[-1])], "S_sharp_q61": str(S),
        "milestones": {str(n): {"time": n + 1, "sequence": n + 1,
            "errors_q61": [str(x) for x in p.errors(history[n])]} for n in (37, 38, 39, 40)},
        "rebased_counterexample": {"C_q61": str(C), "start_state": 38, "next_state": 39,
            "initial_excess_q61": "1", "cross_product_gap": str(gap)}}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    arguments(parser)
    parser.add_argument("--expected-revision", required=True)
    parser.add_argument("--expected-executable-sha256", required=True)
    raise SystemExit(run(parser, worker, "hepta.temporal-feedback.tau1.sharp-b2.integer-check.v1"))
