#!/usr/bin/env python3
"""Sharp inequalities, gated by the exact successful primary report."""
import argparse
from pathlib import Path
import stat
from sharp_support import PRIMARY_SHA, arguments, run


def analyze(raw, case, original, p):
    F, S = p.F, 2 * p.F + 1
    p.need(raw.endswith(b"\n"), case.name + ": missing final newline")
    lines = raw.split(b"\n")[:-1]
    p.need(len(lines) == case.events + 1 and all(0 < len(line) <= 128 * 1024 for line in lines), "row count/size")
    header = p.decode(lines[0], case.name)
    initial = p.parse_state(header["state"], case.events + 1, case.name)
    expected_header = {"type": "initial", "schema": "hepta.temporal-feedback.tau1.v1",
        "scenario": case.name, "seed": case.seed, "maximum_delay": case.delay, "schedule": case.schedule,
        "fairness_B": case.fairness, "events": case.events, "rr_offset": case.rotation,
        "initial_drives_q24": case.initial_drives(), "config_digest": [x.hex() for x in p.CONFIGS]}
    p.object_keys(header, set(expected_header) | {"state"}, case.name)
    p.same({key: header[key] for key in expected_header}, expected_header, case.name)
    for track in range(2):
        for node in range(p.N):
            p.same((initial[track][node].value, initial[track][node].sequence, initial[track][node].time),
                   (F * case.initial_drives()[track][node], 1, 1), "initial scalar state")
    initial_errors = p.errors(initial)
    M0 = max(max(initial_errors) - S, 0)
    history, selections, rng = [initial], [], p.splitmix64(case.seed)
    local, envelope_checks, minimum_slack, negative = 0, 0, [None] * 3, None
    for event in range(case.events):
        row, old, clock = p.decode(lines[event + 1], case.name), history[event], event + 2
        after = p.parse_state(row["after"], case.events + 1, case.name)
        mode, delay, b = 0, [0] * p.N, [0] * p.N
        if case.kind == "main":
            mode = next(rng) % 2
            for node in range(p.N):
                delay[node], b[node] = next(rng) % (case.delay + 1), next(rng) % 17 - 8
        selected = list(range(p.N)) if case.schedule == "sync" else [(event + case.rotation) % p.N]
        sources = [(i + (1 if mode == 0 else p.N - 1)) % p.N for i in selected]
        indices = [max(0, event - delay[i]) for i in selected]
        reads = [[p.trunc0(history[k][track][j].value, F) for k, j in zip(indices, sources)] for track in range(2)]
        drives = [[min(p.H, max(-p.H, p.trunc0(x, 2) + b[i])) for x, i in zip(read, selected)] for read in reads]
        dt = [[clock - old[track][i].time for i in selected] for track in range(2)]
        expected = {"type": "event", "event": event, "clock": clock, "mode": mode,
            "selected": selected, "source_index": sources, "history_index": indices,
            "requested_delay_all": delay, "effective_delay": [event - k for k in indices],
            "external_b_all_q24": b, "read_q24": reads, "drive_q24": drives,
            "local_dt": dt, "clipped": [[False] * len(selected) for _ in range(2)]}
        p.object_keys(row, set(expected) | {"after"}, case.name)
        p.same({key: row[key] for key in expected}, expected, case.name)
        p.same(dt[0], dt[1], "paired dt")
        for track in range(2):
            for i in range(p.N):
                if i in selected:
                    p.same((after[track][i].sequence, after[track][i].time), (old[track][i].sequence + 1, clock), "active clock")
                else:
                    p.same(after[track][i], old[track][i], "full inactive hold")
        for position, i in enumerate(selected):
            d = dt[0][position]
            p.need(d >= 1 and event - indices[position] <= case.delay, "dt/delay bound")
            E, J, new = p.errors(old)[i], p.errors(history[indices[position]])[sources[position]], p.errors(after)[i]
            ceiling = (E + d * F * ((J + 2 * F - 1) // (2 * F)) + d) // (1 + d)
            z, excess = max(E - S, J - S, 0), max(new - S, 0)
            centered = (z + d * F * (z // (2 * F))) // (1 + d)
            slacks = [ceiling - new, centered - excess, 3 * z - 4 * excess]
            p.need(min(slacks) >= 0, f"{case.name}: sharp local failure event={event} node={i} dt={d} Eold={E} J={J} Enew={new} slacks={slacks}")
            minimum_slack = [x if old_min is None else min(x, old_min) for x, old_min in zip(slacks, minimum_slack)]
            local += 1
            if case.kind == "negative_control" and event == 6:
                p.same((i, d, E, J, new), (6, 7, 0, 8 * F, 7 * F // 2), "original negative control")
                p.need(new - (3 * F + 1) == F // 2 - 1, "negative gap")
                negative = original["negative_witness"]
                p.same(negative, {"event": 6, "coordinate": 6, "dt": 7, "old_error_q61": "0",
                    "neighbor_error_q61": str(J), "new_error_q61": str(new), "wrong_bound_q61": str(3 * F + 1),
                    "gap_q61": str(F // 2 - 1)}, "retained negative witness")
        history.append(after)
        selections.append(selected)
    for k, state in enumerate(history):
        m = k // (case.fairness + case.delay)
        for node, E in enumerate(p.errors(state)):
            p.need(E * 4 ** m <= S * 4 ** m + 3 ** m * M0, f"{case.name}: sharp envelope state={k} node={node} E={E}")
            envelope_checks += 1
    for start in range(case.events - case.fairness + 1):
        p.need({i for active in selections[start:start + case.fairness] for i in active} == set(range(p.N)), "fairness")
    p.need(case.kind == "main" or negative is not None, "missing original negative witness")
    p.same(original["initial_errors_q61"], [str(x) for x in initial_errors], "primary initial errors")
    p.same(original["final_errors_q61"], [str(x) for x in p.errors(history[-1])], "primary final errors")
    return {"scenario": case.name, "raw_sha256": p.sha(raw).hex(), "raw_bytes": len(raw), "rows": len(lines),
        "initial_errors_q61": [str(x) for x in initial_errors], "final_errors_q61": [str(x) for x in p.errors(history[-1])],
        "S_sharp_q61": str(S), "M0_sharp_q61": str(M0), "sharp_ceil_checks": local,
        "integer_center_checks": local, "excess_contraction_checks": local, "envelope_checks": envelope_checks,
        "fairness_windows": case.events - case.fairness + 1, "minimum_local_slacks": [str(x) for x in minimum_slack],
        "negative_witness_unchanged": negative}


def worker(args, p):
    for value in (args.expected_primary_report_sha256, args.expected_manifest_sha256):
        p.need(p.HEX64.fullmatch(value) is not None, "expected hashes must be lowercase 64-hex")
    # No trace/manifest access occurs before this exact primary success gate.
    report_bytes = p.read_regular(args.primary_report, 1 << 20)
    p.same(p.sha(report_bytes).hex(), args.expected_primary_report_sha256, "primary report SHA")
    report = p.decode(report_bytes, "primary report")
    gate = {"schema": "hepta.temporal-feedback.tau1.integer-check.v1", "checker_sha256": PRIMARY_SHA,
        "status": "accepted_functional_integer_and_codec_checks", "emission_manifest_unchanged": True,
        "main_scenarios": 32, "negative_controls": 1, "rows_checked": 13480,
        "emitter_kernel_calls_represented": 107996, "checker_new_native_calls": 0}
    p.same({key: report[key] for key in gate}, gate, "primary success gate")
    root = args.traces
    p.need(stat.S_ISDIR(root.lstat().st_mode), "non-symlink trace directory required")
    cases = p.frozen_cases()
    names = {case.name + ".jsonl" for case in cases} | {"MANIFEST.json"}
    p.same({path.name for path in root.iterdir()}, names, "input file set")
    manifest_bytes = p.read_regular(root / "MANIFEST.json", p.MAX_MANIFEST)
    manifest_hash = p.sha(manifest_bytes).hex()
    p.same(manifest_hash, args.expected_manifest_sha256, "manifest external SHA")
    p.same(manifest_hash, report["manifest_sha256"], "manifest primary SHA")
    manifest = p.decode(manifest_bytes, "manifest")
    p.same(manifest["status"], "trace_emitted_not_independently_checked", "unchanged emission status")
    p.same(manifest["compiled_source_revision"], report["expected_revision"], "revision binding")
    p.same(manifest["executable_sha256"], report["expected_executable_sha256"], "executable binding")
    p.need(type(report["scenarios"]) is list and len(report["scenarios"]) == 33, "primary scenario count")
    p.need(type(manifest["files"]) is list and len(manifest["files"]) == 33, "manifest file count")
    results, byte_count = [], 0
    for index, case in enumerate(cases):
        raw = p.read_regular(root / (case.name + ".jsonl"), p.MAX_TRACE)
        byte_count += len(raw)
        p.need(byte_count <= p.MAX_TOTAL - p.MAX_MANIFEST, "input budget")
        p.same(manifest["files"][index], p.file_metadata(case, raw), "manifest ordered file binding")
        original = report["scenarios"][index]
        identity = {"scenario": case.name, "kind": case.kind, "raw_sha256": p.sha(raw).hex(),
            "raw_bytes": len(raw), "rows": case.events + 1, "B": case.fairness, "D": case.delay}
        p.same({key: original[key] for key in identity}, identity, "primary ordered raw binding")
        results.append(analyze(raw, case, original, p))
    totals = {key: sum(result[key] for result in results) for key in
        ("sharp_ceil_checks", "integer_center_checks", "excess_contraction_checks", "envelope_checks", "fairness_windows")}
    p.same(totals, {"sharp_ceil_checks": 53767, "integer_center_checks": 53767,
        "excess_contraction_checks": 53767, "envelope_checks": 94360, "fairness_windows": 13345}, "supplement counts")
    p.same(byte_count, manifest["trace_bytes"], "manifest byte total")
    p.same(p.read_regular(root / "MANIFEST.json", p.MAX_MANIFEST), manifest_bytes, "manifest unchanged")
    p.same(p.read_regular(args.primary_report, 1 << 20), report_bytes, "primary report unchanged")
    p.same({path.name for path in root.iterdir()}, names, "final file set")
    return {"status": "accepted_sharp_supplement_only", "primary_report_sha256": p.sha(report_bytes).hex(),
        "manifest_sha256": manifest_hash, "expected_revision": report["expected_revision"],
        "expected_executable_sha256": report["expected_executable_sha256"], "primary_S_q61": str(p.S),
        "S_sharp_q61": str(2 * p.F + 1), "emitter_kernel_calls_represented": 107996,
        "input_scenarios": 33, "rows_checked": 13480, "clipped_updates": 0,
        "primary_report_and_manifest_unchanged": True, "counts": totals, "scenarios": results}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    arguments(parser)
    parser.add_argument("--primary-report", type=Path, required=True)
    parser.add_argument("--expected-primary-report-sha256", required=True)
    parser.add_argument("--expected-manifest-sha256", required=True)
    raise SystemExit(run(parser, worker, "hepta.temporal-feedback.tau1.sharp-supplement.v1"))
