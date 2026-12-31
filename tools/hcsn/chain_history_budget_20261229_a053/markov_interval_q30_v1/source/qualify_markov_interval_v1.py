"""Exact finite qualifier. Preparing this file does not execute the candidate."""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import resource
import stat
import sys
import time
import traceback
from fractions import Fraction

def need(value, message):
    if not value:
        raise RuntimeError(message)

def exact_file(path, expected):
    path = Path(path)
    before = path.lstat()
    need(stat.S_ISREG(before.st_mode) and not path.is_symlink(), "regular input")
    need(before.st_size == expected["bytes"] <= 2 * 1024 * 1024, "input size")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    with os.fdopen(fd, "rb") as stream:
        held = os.fstat(stream.fileno())
        raw = stream.read(expected["bytes"] + 1)
        after = os.fstat(stream.fileno())
    named = path.lstat()
    def identity(m):
        return m.st_dev, m.st_ino, m.st_size, m.st_mtime_ns, m.st_ctime_ns
    need(identity(before) == identity(held) == identity(after) == identity(named), "stable input")
    need(len(raw) == expected["bytes"] and hashlib.sha256(raw).hexdigest() == expected["sha256"],
         "input SHA")
    return raw

def write_json(path, value):
    raw = (json.dumps(value, ensure_ascii=True, sort_keys=True, indent=2) + "\n").encode()
    need(len(raw) <= 1024 * 1024, "small output bound")
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "wb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def import_exact(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    need(spec is not None and spec.loader is not None, "module spec")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module

def deny_external_effects(event, arguments):
    if (event.startswith("subprocess.") or event.startswith("socket.")
            or event in {"os.system", "os.fork", "os.forkpty", "os.posix_spawn", "os.exec"}):
        raise RuntimeError("qualification disallows process/network effect: " + event)

def execute(plan, root, output):
    began = time.monotonic()
    deadline = began + plan["limits"]["child_wall_seconds"]
    counts = {"transitions": 0, "grid_transitions": 0, "diagnostic_transitions": 0,
              "initial_states": 0, "normal_codec_roundtrips": 0,
              "risk_comparisons": 0, "uniform_bound_checks": 0,
              "ratio_boundaries": 0, "expected_rejections": 0}
    failure, current = None, None
    controls = {"ratios": [], "rejections": []}
    rows_bytes, rows_hash = 0, hashlib.sha256()
    before, after = {}, {}
    row_fd = None
    try:
        need(not output.exists(), "fresh output namespace")
        output.mkdir(mode=0o700)
        for name, expected in plan["inputs"].items():
            exact_file(root / name, expected)
            before[name] = expected
        inputs = json.loads(exact_file(root / "QUALIFICATION_INPUTS_V1.json",
                                       plan["inputs"]["QUALIFICATION_INPUTS_V1.json"]))
        expanded = iter(exact_file(root / "EXPANDED_INPUTS_V1.jsonl",
                                   plan["inputs"]["EXPANDED_INPUTS_V1.jsonl"]).splitlines())
        write_json(output / "INPUT_SEAL.json", {
            "candidate_imports_before_seal": 0, "candidate_transitions_before_seal": 0,
            "input_pins": before, "expanded_rows": inputs["transition_count"]})
        sys.addaudithook(deny_external_effects)
        reference = import_exact("a053_markov_reference_v1", root / "markov_reference_v1.py")
        candidate = import_exact("a053_markov_candidate_v1", root / "markov_interval_q30_v1.py")
        need((candidate.Q, candidate.M, candidate.MAX_CURSOR, candidate.LAYOUT.size)
             == (65536, 1073741824, 4294967295, 24), "candidate constants")
        row_fd = os.open(output / "TRANSITIONS.original.jsonl",
                         os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        tracks = inputs["grid_tracks"] + inputs["diagnostic_tracks"]
        bounds = {t["id"]: reference.width_bound(t["p"], t["h"]) for t in tracks}
        write_json(output / "WIDTH_BOUND_TABLE.json", {
            str(k): None if v is None else [v.numerator, v.denominator] for k, v in bounds.items()})

        def observe(track, position, observation, prior, previous, category):
            nonlocal current, rows_bytes
            need(time.monotonic() < deadline, "child work deadline")
            current = {"track": track["id"], "position": position,
                       "cursor": previous.cursor + 1, "observation": observation}
            expected_input = [track["id"], position, previous.cursor + 1, observation,
                              track["p"], track["h"]]
            need(json.loads(next(expanded)) == expected_input, "sealed expanded input order")
            state = previous.step(observation)
            q = reference.posterior(prior, track["p"], track["h"], observation)
            lo, hi = state.lower_q30, state.upper_q30
            current.update({"q_num": q.numerator, "q_den": q.denominator, "lo": lo, "hi": hi})
            need((state.p_q16, state.h_q16, state.cursor)
                 == (track["p"], track["h"], previous.cursor + 1), "parameter/cursor binding")
            need(0 <= lo <= hi <= candidate.M, "interval order")
            need(lo * q.denominator <= q.numerator * candidate.M <= hi * q.denominator,
                 "exact posterior containment")
            decision = state.decision()
            expected_decision = 1 if lo > candidate.M // 2 else -1 if hi <= candidate.M // 2 else 0
            need(decision == expected_decision, "decision rule")
            need(decision != 1 or 2 * q.numerator > q.denominator, "positive certainty")
            need(decision != -1 or 2 * q.numerator <= q.denominator, "negative/tie certainty")
            minus, plus = state.choose_or_keep(-1), state.choose_or_keep(1)
            need(minus == (decision or -1) and plus == (decision or 1), "choose-or-keep rule")
            dm = reference.risk_numerator(q, minus) - reference.risk_numerator(q, -1)
            dp = reference.risk_numerator(q, plus) - reference.risk_numerator(q, 1)
            need(dm <= 0 and dp <= 0, "same-information conditional risk")
            raw = state.dumps()
            fields = track["p"], track["h"], state.cursor, lo, hi
            need(raw == reference.encode_state(*fields), "independent codec bytes")
            need(reference.decode_state(raw) == fields, "independent codec fields")
            restored = candidate.MarkovIntervalState.loads(raw)
            need(restored == state and restored.dumps() == raw, "normal codec roundtrip")
            bound = bounds[track["id"]]
            if bound is not None:
                need(Fraction(hi - lo, candidate.M) <= bound, "uniform width bound")
            need(q.numerator.bit_length() <= 32 * state.cursor + 1
                 and q.denominator.bit_length() <= 32 * state.cursor + 1,
                 "reference rational bit bound")
            row = [track["id"], position, state.cursor, observation, q.numerator, q.denominator,
                   lo, hi, decision, minus, dm, plus, dp, raw.hex(), int(bound is not None)]
            encoded = (json.dumps(row, separators=(",", ":")) + "\n").encode("ascii")
            need(rows_bytes + len(encoded) <= plan["limits"]["transition_output_bytes"],
                 "transition output byte bound")
            need(os.write(row_fd, encoded) == len(encoded), "short original row write")
            rows_hash.update(encoded)
            rows_bytes += len(encoded)
            counts["transitions"] += 1
            counts[category + "_transitions"] += 1
            counts["normal_codec_roundtrips"] += 1
            counts["risk_comparisons"] += 2
            counts["uniform_bound_checks"] += int(bound is not None)
            return state, q

        for track in tracks:
            state = candidate.MarkovIntervalState.initial(track["p"], track["h"])
            need((state.cursor, state.lower_q30, state.upper_q30)
                 == (0, candidate.M // 2, candidate.M // 2), "uniform prior")
            counts["initial_states"] += 1
            prior = Fraction(1, 2)
            if track["kind"] == "all_binary_prefixes":
                previous_level = {0: (state, prior)}
                for depth in range(1, inputs["grid_depth"] + 1):
                    level = {}
                    for prefix in range(1 << depth):
                        parent, previous_q = previous_level[prefix >> 1]
                        observation = 1 if prefix & 1 else -1
                        level[prefix] = observe(track, prefix, observation, previous_q, parent, "grid")
                    previous_level = level
            else:
                for position, observation in enumerate(track["observations"], 1):
                    state, prior = observe(track, position, observation, prior, state, "diagnostic")
        need(next(expanded, None) is None, "no unexecuted frozen transition")
        for row in inputs["ratio_boundaries"]:
            a, d = row["numerator"], row["denominator"]
            actual = candidate.ratio_bounds(a, d)
            quotient, remainder = divmod(a * candidate.M, d)
            expected = (quotient, quotient + int(remainder != 0))
            current = {"ratio_id": row["id"], "actual": actual, "expected": expected}
            need(actual == expected, "ratio boundary")
            controls["ratios"].append({"id": row["id"], "actual": actual, "expected": expected})
            counts["ratio_boundaries"] += 1
        for row in inputs["rejections"]:
            need(time.monotonic() < deadline, "control deadline")
            current = {"rejection_id": row["id"]}
            outcome = None
            try:
                op, args = row["operation"], row["arguments"]
                if op == "ratio":
                    candidate.ratio_bounds(*args)
                elif op == "initial":
                    candidate.MarkovIntervalState.initial(*args)
                elif op == "state":
                    candidate.MarkovIntervalState(*args)
                elif op == "step":
                    candidate.MarkovIntervalState(*row["state"]).step(args[0])
                elif op == "baseline":
                    candidate.MarkovIntervalState(*row["state"]).choose_or_keep(args[0])
                elif op == "loads":
                    raw = bytes.fromhex(row["hex"])
                    kind = row["raw_type"]
                    if kind == "bytearray":
                        raw = bytearray(raw)
                    elif kind == "memoryview":
                        raw = memoryview(raw)
                    elif kind == "str":
                        raw = raw.decode("latin1")
                    elif kind != "bytes":
                        raise RuntimeError("unknown raw control type")
                    candidate.MarkovIntervalState.loads(raw)
                else:
                    raise RuntimeError("unknown control operation")
            except (ValueError, OverflowError) as exc:
                outcome = {"type": type(exc).__name__, "message": str(exc)}
            current["actual"] = outcome
            need(outcome == row["expected"], "exact rejection mismatch")
            controls["rejections"].append({"id": row["id"], **outcome})
            counts["expected_rejections"] += 1
        need(counts["transitions"] == 22062 and counts["grid_transitions"] == 21420
             and counts["diagnostic_transitions"] == 642 and counts["initial_states"] == 48
             and counts["ratio_boundaries"] == 12
             and counts["expected_rejections"] == inputs["rejection_count"], "fixed completion counts")
        os.fsync(row_fd)
        for name, expected in plan["inputs"].items():
            exact_file(root / name, expected)
            after[name] = expected
        need(time.monotonic() < deadline, "post-input deadline")
    except BaseException as exc:
        failure = {"type": type(exc).__name__, "message": str(exc), "current": current,
                   "traceback": traceback.format_exc(limit=12)}
    finally:
        if row_fd is not None:
            os.close(row_fd)
    controls_pin = write_json(output / "CONTROLS.original.json", controls)
    result = {"schema": "a053.markov-interval.finite-qualification.v1", "attempt": plan["attempt"],
              "success_before_final_store": failure is None, "failure": failure, "counts": counts,
              "input_pins_before": before, "input_pins_after": after,
              "transitions_pin": {"bytes": rows_bytes, "sha256": rows_hash.hexdigest()},
              "controls_pin": controls_pin, "elapsed_seconds": time.monotonic() - began,
              "resources": {"as": list(resource.getrlimit(resource.RLIMIT_AS)),
                            "cpu": list(resource.getrlimit(resource.RLIMIT_CPU)),
                            "fsize": list(resource.getrlimit(resource.RLIMIT_FSIZE)),
                            "affinity": sorted(os.sched_getaffinity(0))},
              "actual_data_or_parameter_fit": False, "ordinary_owner_connected": False,
              "native_calls": 0, "model_calls": 0, "H_calls": 0,
              "scope": "exact functional containment and same-information conditional risk"}
    result_pin = write_json(output / "RESULT.json", result)
    final = {"attempt": plan["attempt"], "result_pin": result_pin,
             "success": failure is None and time.monotonic() < deadline,
             "after_result_seconds": time.monotonic() - began}
    write_json(output / "FINAL_EVENT.json", final)
    post_store_ok = time.monotonic() < deadline
    print(json.dumps({"attempt": plan["attempt"], "success": final["success"] and post_store_ok,
                      "counts": counts, "result_pin": result_pin}, separators=(",", ":")), flush=True)
    return 0 if final["success"] and post_store_ok else 1

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--plan", required=True)
    parser.add_argument("--plan-sha256", required=True)
    args = parser.parse_args()
    raw = Path(args.plan).read_bytes()
    need(len(raw) <= 65536 and hashlib.sha256(raw).hexdigest() == args.plan_sha256, "plan pin")
    plan = json.loads(raw)
    root = Path(args.plan).parent
    need(Path(__file__).resolve() == root / "qualify_markov_interval_v1.py", "qualifier path")
    return execute(plan, root, Path(plan["child_output"]))

if __name__ == "__main__":
    raise SystemExit(main())
