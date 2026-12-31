#!/usr/bin/env python3
"""Exact functional/codec checks of retained traces; zero new native calls.

This checker does not authenticate a host, source artifact or Cell owner.
It neither emits synthetic Rust traces nor changes the emission manifest.
"""
import argparse
from dataclasses import dataclass
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import struct
import sys

if sys.flags.optimize:
    raise SystemExit("check_tau1 refuses Python -O/-OO")

N, F, H = 7, 1 << 37, 8 * (1 << 24)
STATE_LIMIT, S = 1 << 64, 4 * (1 << 37) + 4
MAX_TRACE, MAX_MANIFEST, MAX_TOTAL = 4 << 20, 65536, 64 << 20
HEX64 = re.compile(r"[0-9a-f]{64}\Z", re.ASCII)
HEX40 = re.compile(r"[0-9a-f]{40}\Z", re.ASCII)
DECIMAL = re.compile(r"(?:0|-?[1-9][0-9]*)\Z", re.ASCII)


class Invalid(ValueError):
    pass


def need(condition, message):
    if not condition:
        raise Invalid(message)


def same(actual, expected, where):
    need(type(actual) is type(expected), f"{where}: type mismatch")
    if isinstance(expected, dict):
        need(actual.keys() == expected.keys(), f"{where}: missing or extra keys")
        for key, value in expected.items():
            same(actual[key], value, f"{where}.{key}")
    elif isinstance(expected, list):
        need(len(actual) == len(expected), f"{where}: list length mismatch")
        for index, value in enumerate(expected):
            same(actual[index], value, f"{where}[{index}]")
    else:
        need(actual == expected, f"{where}: value mismatch")


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        need(key not in result, f"duplicate JSON key: {key[:80]!r}")
        result[key] = value
    return result


def json_integer(text):
    need(len(text) <= 17 and DECIMAL.fullmatch(text) is not None,
         "noncanonical or oversized JSON integer")
    value = int(text)
    need(abs(value) <= (1 << 53) - 1, "large integer must be a decimal string")
    return value


def no_float(text):
    raise Invalid(f"floating-point/nonfinite JSON token forbidden: {text[:40]}")


def decode(raw, where):
    try:
        return json.loads(raw.decode("utf-8"), object_pairs_hook=unique_object,
                          parse_int=json_integer, parse_float=no_float, parse_constant=no_float)
    except (UnicodeError, json.JSONDecodeError) as error:
        raise Invalid(f"{where}: invalid UTF-8/JSON") from error


def read_regular(path, limit):
    first = path.lstat()
    need(stat.S_ISREG(first.st_mode), f"{path.name}: not a regular non-symlink file")
    need(0 < first.st_size <= limit, f"{path.name}: size outside bound")
    with path.open("rb") as source:
        before = os.fstat(source.fileno())
        need((before.st_dev, before.st_ino) == (first.st_dev, first.st_ino),
             f"{path.name}: replaced before read")
        raw = source.read(limit + 1)
        after = os.fstat(source.fileno())
    fields = ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns")
    need(all(getattr(before, field) == getattr(after, field) for field in fields),
         f"{path.name}: changed during read")
    need(len(raw) == first.st_size and len(raw) <= limit, f"{path.name}: size changed")
    return raw


def trunc0(numerator, denominator):
    need(denominator > 0, "nonpositive denominator")
    quotient = abs(numerator) // denominator
    return -quotient if numerator < 0 else quotient


def sha(data):
    return hashlib.sha256(data).digest()


def text_sha(text):
    return sha(text.encode("ascii"))


CONFIGS = [sha(b"hepta.cell.temporal-trace.config.v2"
               + text_sha(f"temporal-feedback/head/{node}")
               + text_sha("temporal-feedback/normalization")
               + struct.pack(">QQQQ", 1, 1, 1, 37)) for node in range(N)]


def checkpoint_digest(case, track, node, sequence, time, drive, state, previous):
    binding = sha(text_sha("temporal-feedback/ndu")
                  + text_sha(f"{case}/{track}/{node}/{sequence}/{time}/{drive}")
                  + struct.pack(">qq", drive, 0))
    material = (b"hepta.cell.temporal-trace.checkpoint.v2" + CONFIGS[node]
                + text_sha(f"temporal-feedback/scope/{node}")
                + text_sha("temporal-feedback/tau1-half-feedback")
                + text_sha(f"temporal-feedback/body/{node}")
                + bytes.fromhex(previous) + binding + struct.pack(">QQQ", sequence, time, 1)
                + state.to_bytes(16, "big", signed=True))
    return sha(material).hex()


@dataclass(frozen=True)
class Cell:
    value: int
    sequence: int
    time: int
    digest: str


def object_keys(value, expected, where):
    need(type(value) is dict and value.keys() == set(expected), f"{where}: object keys differ")


def bounded_int(value, lower, upper, where):
    need(type(value) is int and lower <= value <= upper, f"{where}: integer outside bounds")
    return value


def q61_integer(value):
    need(type(value) is str and len(value) <= 21 and DECIMAL.fullmatch(value) is not None,
         "Q61 must be a canonical decimal string")
    number = int(value)
    need(abs(number) <= STATE_LIMIT, "Q61 outside actual kernel state range")
    return number


def parse_state(value, maximum_time, where):
    need(type(value) is list and len(value) == 2, f"{where}: expected two tracks")
    result = []
    for track, record in enumerate(value):
        object_keys(record, ("q61", "sequence", "time", "checkpoint_digest"), where)
        for array in record.values():
            need(type(array) is list and len(array) == N, f"{where}: expected seven coordinates")
        cells = []
        for node in range(N):
            digest = record["checkpoint_digest"][node]
            need(type(digest) is str and HEX64.fullmatch(digest) is not None,
                 f"{where}[{track},{node}]: malformed checkpoint digest")
            cells.append(Cell(q61_integer(record["q61"][node]),
                              bounded_int(record["sequence"][node], 1, maximum_time, where),
                              bounded_int(record["time"][node], 1, maximum_time, where), digest))
        result.append(cells)
    return result


@dataclass(frozen=True)
class Case:
    seed: int
    delay: int
    schedule: str
    kind: str = "main"

    @property
    def name(self):
        return (f"seed{self.seed}-d{self.delay}-{self.schedule}" if self.kind == "main"
                else "negative-fixed-gain-rr-dt7")

    @property
    def events(self):
        return 420 if self.kind == "main" else 7

    @property
    def fairness(self):
        return 1 if self.schedule == "sync" else 7

    @property
    def rotation(self):
        return self.seed % N if self.kind == "main" else 0

    def initial_drives(self):
        if self.kind != "main":
            return [[16, 0, 0, 0, 0, 0, 0], [0] * N]
        base = [H, -H, H - 1, -H + 1, 1, -1, 0]
        first = [base[(node + self.rotation) % N] for node in range(N)]
        return [first, [-value for value in first]]


def frozen_cases():
    cases = [Case(seed, delay, schedule) for seed in (0, 1, 17, 97)
             for delay in (0, 1, 3, 9) for schedule in ("sync", "rr")]
    return cases + [Case(0, 0, "rr", "negative_control")]


def splitmix64(seed):
    mask = (1 << 64) - 1
    state = seed
    while True:
        state = (state + 0x9E3779B97F4A7C15) & mask
        value = ((state ^ (state >> 30)) * 0xBF58476D1CE4E5B9) & mask
        value = ((value ^ (value >> 27)) * 0x94D049BB133111EB) & mask
        yield value ^ (value >> 31)


COUNTERS = ("initialization_checks", "step_formula_checks", "checkpoint_digest_checks",
            "inactive_full_state_checks", "local_inequality_checks", "q_row_checks",
            "envelope_coordinate_checks", "fairness_windows", "fairness_coordinate_checks",
            "delay_checks", "track_read_drive_checks", "rng_draws", "clipped_updates")


def errors(pair):
    return [abs(pair[0][node].value - pair[1][node].value) for node in range(N)]


def envelope(pair, state_index, case, initial_excess, counts):
    power = state_index // (case.fairness + case.delay)
    three, four = 3 ** power, 4 ** power
    for node, error in enumerate(errors(pair)):
        need(error * four <= S * four + three * initial_excess,
             f"{case.name}: envelope failed at state {state_index}, coordinate {node}")
        counts["envelope_coordinate_checks"] += 1


def check_case(raw, case):
    need(raw.endswith(b"\n"), f"{case.name}: final newline missing")
    lines = raw.split(b"\n")[:-1]
    need(len(lines) == case.events + 1, f"{case.name}: missing/extra rows")
    need(all(0 < len(line) <= 128 * 1024 for line in lines), f"{case.name}: invalid line size")
    counts = dict.fromkeys(COUNTERS, 0)
    initial_drives = case.initial_drives()
    expected_header = {"type": "initial", "schema": "hepta.temporal-feedback.tau1.v1",
                       "scenario": case.name, "seed": case.seed, "maximum_delay": case.delay,
                       "schedule": case.schedule, "fairness_B": case.fairness,
                       "events": case.events, "rr_offset": case.rotation,
                       "initial_drives_q24": initial_drives,
                       "config_digest": [config.hex() for config in CONFIGS]}
    header = decode(lines[0], case.name)
    object_keys(header, set(expected_header) | {"state"}, case.name)
    same({key: header[key] for key in expected_header}, expected_header, case.name + ".initial")
    initial = parse_state(header["state"], case.events + 1, case.name + ".initial.state")
    for track in range(2):
        for node in range(N):
            drive = initial_drives[track][node]
            value = F * drive
            digest = checkpoint_digest(case.name, track, node, 1, 1, drive, value, "0" * 64)
            same(initial[track][node], Cell(value, 1, 1, digest), case.name + ".initial.checkpoint")
            counts["initialization_checks"] += 1
            counts["checkpoint_digest_checks"] += 1
    initial_errors = errors(initial)
    initial_excess = max(max(initial_errors) - S, 0)
    envelope(initial, 0, case, initial_excess, counts)
    history, selected_log = [initial], []
    rng = splitmix64(case.seed)
    minimum_local_slack, negative_witness = None, None
    dt_histogram = {}
    for event in range(case.events):
        where = f"{case.name}.event[{event}]"
        row = decode(lines[event + 1], where)
        need(type(row) is dict and "after" in row, where + ": missing after state")
        after = parse_state(row["after"], case.events + 1, where + ".after")
        before, clock = history[event], event + 2
        requested, external, mode = [0] * N, [0] * N, 0
        if case.kind == "main":
            mode = next(rng) % 2
            for node in range(N):
                requested[node] = next(rng) % (case.delay + 1)
                external[node] = next(rng) % 17 - 8
            counts["rng_draws"] += 15
        selected = list(range(N)) if case.schedule == "sync" else [(event + case.rotation) % N]
        sources = [(node + (1 if mode == 0 else N - 1)) % N for node in selected]
        indices = [max(0, event - requested[node]) for node in selected]
        effective = [event - index for index in indices]
        reads, drives, local_dt, clipped = [[], []], [[], []], [[], []], [[], []]
        for track in range(2):
            for position, node in enumerate(selected):
                old = before[track][node]
                dt = clock - old.time
                need(dt > 0, where + ": nonpositive actual dt")
                read = trunc0(history[indices[position]][track][sources[position]].value, F)
                unbounded = trunc0(read, 2) + external[node]
                drive = min(H, max(-H, unbounded))
                # Independent direct numerator, not Rust's overflow-avoidance decomposition.
                value = trunc0(old.value + dt * F * drive, 1 + dt)
                digest = checkpoint_digest(case.name, track, node, old.sequence + 1,
                                           clock, drive, value, old.digest)
                same(after[track][node], Cell(value, old.sequence + 1, clock, digest),
                     f"{where}.checkpoint[{track},{node}]")
                reads[track].append(read)
                drives[track].append(drive)
                local_dt[track].append(dt)
                clipped[track].append(drive != unbounded)
                counts["step_formula_checks"] += 1
                counts["checkpoint_digest_checks"] += 1
                counts["track_read_drive_checks"] += 1
                counts["clipped_updates"] += int(drive != unbounded)
            for node in set(range(N)) - set(selected):
                same(after[track][node], before[track][node], f"{where}.held[{track},{node}]")
                counts["inactive_full_state_checks"] += 1
        same(local_dt[0], local_dt[1], where + ".paired_actual_dt")
        expected = {"type": "event", "event": event, "clock": clock, "mode": mode,
                    "selected": selected, "source_index": sources, "history_index": indices,
                    "requested_delay_all": requested, "effective_delay": effective,
                    "external_b_all_q24": external, "read_q24": reads, "drive_q24": drives,
                    "local_dt": local_dt, "clipped": clipped}
        object_keys(row, set(expected) | {"after"}, where)
        same({key: row[key] for key in expected}, expected, where)
        for position, node in enumerate(selected):
            dt = local_dt[0][position]
            dt_histogram[str(dt)] = dt_histogram.get(str(dt), 0) + 1
            need(0 <= effective[position] <= case.delay, where + ": delay exceeds D")
            counts["delay_checks"] += 1
            need(4 * (2 + dt) <= 6 * (1 + dt), where + ": gain row exceeds 3/4")
            counts["q_row_checks"] += 1
            old_error, new_error = errors(before)[node], errors(after)[node]
            neighbor_error = errors(history[indices[position]])[sources[position]]
            lhs = 2 * (1 + dt) * new_error
            rhs = 2 * old_error + dt * neighbor_error + 2 * dt * F + 2 * (1 + dt)
            need(lhs <= rhs, where + ": local integer comparison failed")
            counts["local_inequality_checks"] += 1
            slack = rhs - lhs
            minimum_local_slack = slack if minimum_local_slack is None else min(minimum_local_slack, slack)
            if case.kind == "negative_control" and event == 6:
                same((node, dt, old_error, neighbor_error, new_error),
                     (6, 7, 0, 8 * F, 7 * F // 2), where + ".negative_control")
                wrong_bound = 3 * F + 1
                need(new_error > wrong_bound and new_error - wrong_bound == F // 2 - 1,
                     where + ": expected fixed-row counterexample absent")
                negative_witness = {"event": event, "coordinate": node, "dt": dt,
                                    "old_error_q61": str(old_error), "neighbor_error_q61": str(neighbor_error),
                                    "new_error_q61": str(new_error), "wrong_bound_q61": str(wrong_bound),
                                    "gap_q61": str(new_error - wrong_bound)}
        history.append(after)
        selected_log.append(row["selected"])
        envelope(after, event + 1, case, initial_excess, counts)
    for start in range(case.events - case.fairness + 1):
        covered = {node for selected in selected_log[start:start + case.fairness] for node in selected}
        need(covered == set(range(N)), f"{case.name}: unfair window starting at {start}")
        counts["fairness_windows"] += 1
        counts["fairness_coordinate_checks"] += N
    need(counts["clipped_updates"] == 0, case.name + ": clipping outside frozen coverage")
    need(case.kind == "main" or negative_witness is not None, case.name + ": negative witness missing")
    return {"scenario": case.name, "kind": case.kind, "raw_sha256": sha(raw).hex(),
            "raw_bytes": len(raw), "rows": len(lines), "B": case.fairness, "D": case.delay,
            "initial_errors_q61": [str(value) for value in initial_errors],
            "final_errors_q61": [str(value) for value in errors(history[-1])],
            "S_q61": str(S), "M0_q61": str(initial_excess),
            "minimum_local_integer_slack": str(minimum_local_slack), "dt_histogram": dt_histogram,
            "counts": counts, "negative_witness": negative_witness}


def file_metadata(case, raw):
    updates = case.events * (N if case.schedule == "sync" else 1) * 2
    return {"file": case.name + ".jsonl", "bytes": len(raw), "sha256": sha(raw).hex(),
            "kind": case.kind, "seed": case.seed, "D": case.delay, "B": case.fairness,
            "events": case.events, "rows": case.events + 1,
            "initial_kernel_calls": 2 * N, "event_kernel_calls": updates}


def check_directory(root, revision, executable_sha):
    need(stat.S_ISDIR(root.lstat().st_mode), "trace root must be a non-symlink directory")
    cases = frozen_cases()
    expected_names = {case.name + ".jsonl" for case in cases} | {"MANIFEST.json"}
    need({path.name for path in root.iterdir()} == expected_names, "extra/missing trace-directory entries")
    manifest_bytes = read_regular(root / "MANIFEST.json", MAX_MANIFEST)
    manifest = decode(manifest_bytes, "MANIFEST.json")
    constants = {"schema": "hepta.temporal-feedback.tau1.manifest.v1",
                 "status": "trace_emitted_not_independently_checked",
                 "source_file": "temporal_feedback_tau1.rs", "compiled_source_revision": revision,
                 "executable_sha256": executable_sha, "main_scenarios": 32, "negative_controls": 1,
                 "main_events": 13440, "all_rows": 13480, "actual_kernel_calls": 107996,
                 "max_total_output_bytes": MAX_TOTAL, "width_per_kernel": 1, "coordinates": N,
                 "trajectories": 2, "tau_micros": 1, "F_q61_per_q24": str(F), "H_drive_q24": H,
                 "initial_time": 1, "external_b_q24_min": -8, "external_b_q24_max": 8,
                 "comparison": {"q": "3/4", "R_q24": f"{F + 1}/{F}", "S_q61": str(S)},
                 "mode0_source": "(i+1)%7", "mode1_source": "(i+6)%7",
                 "rng": "SplitMix64: one mode then delay,b for each coordinate per main event"}
    object_keys(manifest, set(constants) | {"trace_bytes", "files"}, "manifest")
    same({key: manifest[key] for key in constants}, constants, "manifest")
    bounded_int(manifest["trace_bytes"], 1, MAX_TOTAL - MAX_MANIFEST, "manifest.trace_bytes")
    need(type(manifest["files"]) is list and len(manifest["files"]) == len(cases),
         "manifest must list exactly 33 ordered files")
    results, total_bytes, totals = [], 0, dict.fromkeys(COUNTERS, 0)
    for index, case in enumerate(cases):
        raw = read_regular(root / (case.name + ".jsonl"), MAX_TRACE)
        same(manifest["files"][index], file_metadata(case, raw), f"manifest.files[{index}]")
        total_bytes += len(raw)
        need(total_bytes <= MAX_TOTAL - MAX_MANIFEST, "trace byte budget exceeded")
        result = check_case(raw, case)
        results.append(result)
        for name in COUNTERS:
            totals[name] += result["counts"][name]
    same(manifest["trace_bytes"], total_bytes, "manifest.trace_bytes")
    need(total_bytes + len(manifest_bytes) <= MAX_TOTAL, "total output budget exceeded")
    expected_counts = {"initialization_checks": 462, "step_formula_checks": 107534,
                       "checkpoint_digest_checks": 107996, "inactive_full_state_checks": 80724,
                       "local_inequality_checks": 53767, "q_row_checks": 53767,
                       "envelope_coordinate_checks": 94360, "fairness_windows": 13345,
                       "fairness_coordinate_checks": 93415, "delay_checks": 53767,
                       "track_read_drive_checks": 107534, "rng_draws": 201600, "clipped_updates": 0}
    same(totals, expected_counts, "aggregate independently checked counts")
    need({path.name for path in root.iterdir()} == expected_names, "directory entries changed during check")
    need(read_regular(root / "MANIFEST.json", MAX_MANIFEST) == manifest_bytes, "manifest changed during check")
    return {"status": "accepted_functional_integer_and_codec_checks",
            "manifest_sha256": sha(manifest_bytes).hex(), "manifest_status": manifest["status"],
            "emission_manifest_unchanged": True, "main_scenarios": 32, "negative_controls": 1,
            "rows_checked": sum(result["rows"] for result in results),
            "trace_bytes": total_bytes, "counts": totals,
            "emitter_kernel_calls_represented": totals["checkpoint_digest_checks"],
            "checker_new_native_calls": 0, "scenarios": results}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("traces", type=Path)
    parser.add_argument("--output", type=Path, required=True, help="new JSON result file outside traces")
    parser.add_argument("--expected-revision", required=True)
    parser.add_argument("--expected-executable-sha256", required=True)
    args = parser.parse_args()
    if HEX40.fullmatch(args.expected_revision) is None:
        parser.error("--expected-revision must be a complete lowercase 40-hex revision")
    if HEX64.fullmatch(args.expected_executable_sha256) is None:
        parser.error("--expected-executable-sha256 must be lowercase 64-hex")
    root, output = args.traces, args.output
    if root.resolve() == output.resolve() or root.resolve() in output.resolve().parents:
        parser.error("--output must be outside the trace directory")
    common = {"schema": "hepta.temporal-feedback.tau1.integer-check.v1",
              "checker_sha256": sha(Path(__file__).read_bytes()).hex(),
              "expected_revision": args.expected_revision,
              "expected_executable_sha256": args.expected_executable_sha256,
              "scope": "functional integer/codec verification; no host/source/owner authentication",
              "checker_new_native_calls": 0}
    try:
        destination = output.open("x", encoding="utf-8")
    except OSError as error:
        print(f"exclusive output creation failed: {error}", file=sys.stderr)
        return 2
    with destination:
        try:
            result = check_directory(root, args.expected_revision, args.expected_executable_sha256)
            exit_code = 0
        except (Invalid, OSError) as error:
            result = {"status": "rejected", "reason": str(error)}
            exit_code = 1
        except Exception as error:
            result = {"status": "checker_error", "reason": f"{type(error).__name__}: {error}"}
            exit_code = 2
        json.dump({**common, **result}, destination, ensure_ascii=True, sort_keys=True, indent=2)
        destination.write("\n")
        destination.flush()
        os.fsync(destination.fileno())
    print(result["status"])
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
