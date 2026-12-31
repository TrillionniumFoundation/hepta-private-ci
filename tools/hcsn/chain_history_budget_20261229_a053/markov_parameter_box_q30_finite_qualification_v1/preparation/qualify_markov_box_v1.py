"""Finite parameter-box qualifier. SOURCE_ONLY until separately authorized."""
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


def fields(state):
    return (state.p_lower_q16, state.p_upper_q16, state.h_lower_q16,
            state.h_upper_q16, state.cursor, state.lower_q30, state.upper_q30)


def fraction_record(x):
    return [x.numerator, x.denominator]


def write_all(fd, raw):
    remaining = memoryview(raw)
    while remaining:
        n = os.write(fd, remaining)
        need(n > 0, "positive output progress")
        remaining = remaining[n:]


def execute(plan, root, output):
    began = time.monotonic()
    deadline = began + plan["limits"]["child_wall_seconds"]
    need(not output.exists(), "fresh output namespace")
    output.mkdir(mode=0o700)
    before, after = {}, {}
    counts = {name: 0 for name in plan["expected_counts"]}
    controls = {"ratios": [], "rejections": [], "format_only_witness": None}
    initial_records = []
    metrics = {"reference_max_integer_bits": 0, "product_case_counts": {}}
    failure, current, row_fd = None, None, None
    rows_bytes, rows_hash = 0, hashlib.sha256()

    def measure(*values):
        for value in values:
            need(isinstance(value, Fraction), "exact Fraction reference")
            bits = max(abs(value.numerator).bit_length(), value.denominator.bit_length())
            need(bits <= plan["limits"]["reference_integer_bits"], "reference bit bound")
            metrics["reference_max_integer_bits"] = max(metrics["reference_max_integer_bits"], bits)

    try:
        for name, expected in plan["inputs"].items():
            exact_file(root / name, expected)
            before[name] = expected
        inputs = json.loads(exact_file(root / "BOX_INPUTS_V1.json",
                                       plan["inputs"]["BOX_INPUTS_V1.json"]))
        need(inputs["schema"] == "a053.markov-box.fixed-inputs.v1"
             and inputs["counts"] == plan["expected_counts"], "exact fixed count contract")
        expanded = iter(exact_file(root / "EXPANDED_BOX_INPUTS_V1.jsonl",
                                   plan["inputs"]["EXPANDED_BOX_INPUTS_V1.jsonl"]).splitlines())
        old_lines = exact_file(root / "V1_SELECTED_TRANSITIONS.original.jsonl",
                               plan["inputs"]["V1_SELECTED_TRANSITIONS.original.jsonl"]).splitlines(keepends=True)
        old_index = json.loads(exact_file(root / "V1_SELECTED_ROWS_INDEX_V1.json",
                                         plan["inputs"]["V1_SELECTED_ROWS_INDEX_V1.json"]))
        need(len(old_lines) == len(old_index["selected_lines"]) == 20, "retained point rows")
        retained = {}
        for line, item in zip(old_lines, old_index["selected_lines"]):
            need(len(line) == item["bytes"] and hashlib.sha256(line).hexdigest() == item["sha256"],
                 "retained exact line")
            key = (item["new_track_id"], item["step"])
            need(key not in retained, "unique retained row")
            retained[key] = json.loads(line)
        write_json(output / "INPUT_SEAL.json", {
            "candidate_imports_before_seal": 0, "reference_imports_before_seal": 0,
            "candidate_steps_before_seal": 0, "V1_algorithm_calls": 0,
            "input_pins": before, "expanded_rows": plan["expected_counts"]["transitions"]})
        sys.addaudithook(deny_external_effects)
        reference = import_exact("a053_markov_box_reference_v1", root / "box_reference_v1.py")
        candidate = import_exact("a053_markov_box_candidate_v1", root / "markov_parameter_box_q30_v1.py")
        cls = candidate.MarkovParameterBoxState
        need((candidate.Q, candidate.M, candidate.MAX_CURSOR, candidate.LAYOUT.size)
             == (65536, 1073741824, 4294967295, 32), "candidate constants")
        row_fd = os.open(output / "TRANSITIONS.original.jsonl",
                         os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        used_retained = set()
        for track in inputs["tracks"]:
            need(time.monotonic() < deadline, "track deadline")
            box = track["box"]
            pl, pu, hl, hu = box
            initial_interval = tuple(track["initial_interval"])
            history = track["history"]
            initial_cursor = track["initial_cursor"]
            need(initial_cursor == len(history), "restore cursor/history binding")
            if track["initialization"] == "uniform":
                need(history == [] and initial_interval == (candidate.M // 2,) * 2, "uniform contract")
                state = cls.initial(*box)
                counts["uniform_initializations"] += 1
            else:
                if track["initialization"] == "analytic_first_plus":
                    need(history == [1] and initial_interval
                         == (pl * (candidate.M // candidate.Q), pu * (candidate.M // candidate.Q)),
                         "all-model first-observation certificate")
                else:
                    need(track["initialization"] == "full_support"
                         and initial_interval == (0, candidate.M), "all-model full support certificate")
                raw = reference.manual_box_codec(box + [initial_cursor] + list(initial_interval))
                state = cls.loads(raw)
                need(state.dumps() == raw, "restoration exact raw layout")
                counts["restored_initializations"] += 1
            need(fields(state) == tuple(box) + (initial_cursor,) + initial_interval, "initial state binding")
            oracle_bounds = initial_interval
            truths = []
            for model_index, declaration in enumerate(track["true_parameters"]):
                p, h = reference.parameter(declaration["p"]), reference.parameter(declaration["h"])
                need(Fraction(pl, candidate.Q) <= p <= Fraction(pu, candidate.Q)
                     and Fraction(hl, candidate.Q) <= h <= Fraction(hu, candidate.Q), "true parameters inside box")
                need((p * candidate.Q).denominator != 1
                     if declaration["p_is_non_q16_grid"] else (p * candidate.Q).denominator == 1,
                     "p non-grid declaration")
                need((h * candidate.Q).denominator != 1
                     if declaration["h_is_non_q16_grid"] else (h * candidate.Q).denominator == 1,
                     "h non-grid declaration")
                weights, q = reference.initial_weights(), Fraction(1, 2)
                for observation in history:
                    weights, q = reference.advance_weights(weights, p, h, observation)
                    counts["reference_history_updates"] += 1
                    measure(*weights, q)
                need(Fraction(initial_interval[0], candidate.M) <= q
                     <= Fraction(initial_interval[1], candidate.M), "declared restoration contains true posterior")
                truths.append({"index": model_index, "p": p, "h": h, "weights": weights, "q": q})
            initial_records.append({
                "track": track["id"], "box": box, "initialization": track["initialization"],
                "cursor": initial_cursor, "bounds": list(initial_interval), "history": history,
                "coverage_scope": "uniform/analytic first-observation/full-support proof; no inference from loads",
                "truth_posteriors": [fraction_record(x["q"]) for x in truths]})
            counts["tracks"] += 1
            for step, observation in enumerate(track["observations"], 1):
                need(time.monotonic() < deadline, "child step deadline")
                current = {"track": track["id"], "step": step,
                           "cursor": initial_cursor + step, "observation": observation}
                expected_input = {**current, "box": box}
                need(json.loads(next(expanded)) == expected_input, "frozen expanded input order")
                previous_fields = fields(state)
                new_state = state.step(observation)
                need(fields(state) == previous_fields, "prior immutable state")
                oracle = reference.interval_update(oracle_bounds, box, observation)
                oracle_bounds = oracle["bounds"]
                counts["interval_oracle_updates"] += 1
                state = new_state
                lo, hi = state.lower_q30, state.upper_q30
                need(fields(state) == tuple(box) + (initial_cursor + step, lo, hi), "box/cursor immutable binding")
                need((lo, hi) == oracle_bounds, "independent exact enclosure endpoints")
                for name in ("prediction_lower", "prediction_upper", "posterior_lower", "posterior_upper"):
                    measure(oracle[name])
                tag = oracle["product_case"]
                metrics["product_case_counts"][tag] = metrics["product_case_counts"].get(tag, 0) + 1
                if hl < candidate.Q // 2 < hu:
                    need(tag.startswith("cross/"), "cross-midpoint h sign branch")
                decision = state.decision()
                expected_decision = 1 if lo > candidate.M // 2 else -1 if hi <= candidate.M // 2 else 0
                need(decision == expected_decision, "decision rule")
                exact_branch = (1 if oracle["posterior_lower"] >= Fraction(1, 2) + Fraction(1, candidate.M)
                                else -1 if oracle["posterior_upper"] <= Fraction(1, 2) else 0)
                need(decision == exact_branch, "exact quantized branch threshold")
                choices = [state.choose_or_keep(-1), state.choose_or_keep(1)]
                need(choices == [decision or -1, decision or 1], "same-information baseline choices")
                raw = state.dumps()
                need(raw == reference.manual_box_codec(list(fields(state))), "independent 32-byte layout")
                restored = cls.loads(raw)
                need(fields(restored) == fields(state) and restored.dumps() == raw, "normal codec roundtrip")
                counts["normal_codec_roundtrips"] += 1
                if track["expected_decisions"] is not None:
                    need(decision == track["expected_decisions"][step - 1], "frozen symbolic decision")
                if track["strict_cross_midpoint"]:
                    need(lo < candidate.M // 2 < hi and decision == 0, "strict p crossing requires fallback")
                    need(hi - lo >= (pu - pl) * (candidate.M // candidate.Q), "parameter-width floor")
                    counts["strict_cross_steps"] += 1
                if track["id"] in ("B06", "B07", "B08"):
                    counts["midpoint_decision_checks"] += 1
                records = []
                for model in truths:
                    weights, q = reference.advance_weights(model["weights"], model["p"], model["h"], observation)
                    model["weights"], model["q"] = weights, q
                    measure(*weights, q)
                    need(Fraction(lo, candidate.M) <= q <= Fraction(hi, candidate.M), "true non-grid posterior containment")
                    need(decision != 1 or q > Fraction(1, 2), "certain plus under true law")
                    need(decision != -1 or q <= Fraction(1, 2), "certain minus under true law")
                    deltas = [reference.risk(choices[i], q) - reference.risk(base, q)
                              for i, base in enumerate((-1, 1))]
                    measure(*deltas)
                    need(all(x <= 0 for x in deltas), "same-information conditional risk nonincrease")
                    counts["truth_posterior_checks"] += 1
                    counts["risk_comparisons"] += 2
                    records.append({"model_index": model["index"], "p": fraction_record(model["p"]),
                        "h": fraction_record(model["h"]), "joint_weights": [fraction_record(x) for x in weights],
                        "posterior": fraction_record(q), "risk_delta_minus": fraction_record(deltas[0]),
                        "risk_delta_plus": fraction_record(deltas[1])})
                legacy_projection = None
                if track["legacy_track_id"] is not None:
                    key = (track["id"], step)
                    old = retained[key]
                    need(old[0] == track["legacy_track_id"] and old[2] == initial_cursor + step
                         and old[3] == observation, "retained original row identity")
                    legacy_projection = reference.manual_point_projection(pl, hl, state.cursor, lo, hi)
                    need(legacy_projection.hex() == old[13] and len(legacy_projection) == 24,
                         "MIQ1 projected bytes equal retained V1")
                    need([lo, hi, decision] == old[6:9] and choices == [old[9], old[11]], "retained point state decisions")
                    need(truths[0]["q"] == Fraction(old[4], old[5]), "retained exact point posterior")
                    need(key not in used_retained, "one comparison per retained row")
                    used_retained.add(key)
                    counts["legacy_row_checks"] += 1
                record = {**current, "box": box, "bounds": [lo, hi], "decision": decision,
                    "choices": choices, "codec_hex": raw.hex(), "interval_reference": {
                        "product_case": tag, "prediction": [fraction_record(oracle["prediction_lower"]),
                                                            fraction_record(oracle["prediction_upper"])],
                        "posterior": [fraction_record(oracle["posterior_lower"]),
                                      fraction_record(oracle["posterior_upper"])]},
                    "truths": records, "retained_MIQ1_projection_hex": None if legacy_projection is None else legacy_projection.hex()}
                encoded = (json.dumps(record, sort_keys=True, separators=(",", ":")) + "\n").encode()
                need(len(encoded) <= 65536 and rows_bytes + len(encoded) <= plan["limits"]["transition_output_bytes"],
                     "bounded serialized original rows")
                write_all(row_fd, encoded)
                rows_bytes += len(encoded)
                rows_hash.update(encoded)
                counts["transitions"] += 1
        need(next(expanded, None) is None and len(used_retained) == 20, "all frozen rows consumed")
        for row in inputs["ratio_boundaries"]:
            need(time.monotonic() < deadline, "ratio deadline")
            current = {"ratio": row["id"]}
            actual = candidate.ratio_bounds(row["numerator"], row["denominator"])
            exact = Fraction(row["numerator"], row["denominator"])
            expected = reference.outward_direct(exact, exact)
            need(actual == expected, "independent direct ratio rounding")
            controls["ratios"].append({"id": row["id"], "actual": list(actual), "expected": list(expected)})
            counts["ratio_boundaries"] += 1
        witness = inputs["format_only_witness"]
        accepted = cls.loads(bytes.fromhex(witness["raw_hex"]))
        need(fields(accepted) == tuple(witness["state"]), "format-only witness loads exact")
        weights, q = reference.initial_weights(), Fraction(1, 2)
        p = reference.parameter(witness["true_parameters"]["p"])
        h = reference.parameter(witness["true_parameters"]["h"])
        for observation in witness["history"]:
            weights, q = reference.advance_weights(weights, p, h, observation)
            counts["semantic_witness_reference_updates"] += 1
        measure(*weights, q)
        need(not Fraction(accepted.lower_q30, candidate.M) <= q
             <= Fraction(accepted.upper_q30, candidate.M), "loads does not certify history")
        controls["format_only_witness"] = {"id": witness["id"], "format_accepted": True,
            "exact_history_posterior": fraction_record(q), "outside_loaded_interval": True,
            "candidate_steps_from_invalid_restore": 0}
        counts["format_only_witnesses"] += 1
        for row in inputs["rejections"]:
            need(time.monotonic() < deadline, "negative-control deadline")
            current = {"rejection": row["id"], "operation": row["operation"]}
            outcome = None
            try:
                op, args = row["operation"], row["arguments"]
                if op == "ratio":
                    candidate.ratio_bounds(*args)
                elif op == "initial":
                    cls.initial(*args)
                elif op == "state":
                    cls(*args)
                elif op == "step":
                    cls(*row["state"]).step(*args)
                elif op == "baseline":
                    cls(*row["state"]).choose_or_keep(*args)
                elif op == "loads":
                    data = bytes.fromhex(row["hex"])
                    if row["raw_type"] == "bytearray":
                        data = bytearray(data)
                    elif row["raw_type"] == "memoryview":
                        data = memoryview(data)
                    elif row["raw_type"] == "str":
                        data = row["hex"]
                    else:
                        need(row["raw_type"] == "bytes", "frozen raw type")
                    cls.loads(data)
                else:
                    raise RuntimeError("unknown frozen operation")
            except Exception as exc:
                outcome = {"type": type(exc).__name__, "message": str(exc)}
            need(outcome == row["expected"], "exact rejection mismatch")
            controls["rejections"].append({"id": row["id"], **outcome})
            counts["expected_rejections"] += 1
        need(counts == plan["expected_counts"], "exact full completion counts")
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
    initial_pin = write_json(output / "INITIAL_STATES.original.json", initial_records)
    result = {"schema": "a053.markov-box.finite-qualification.v1", "attempt": plan["attempt"],
              "success_before_final_store": failure is None, "failure": failure, "counts": counts,
              "input_pins_before": before, "input_pins_after": after, "metrics": metrics,
              "transitions_pin": {"bytes": rows_bytes, "sha256": rows_hash.hexdigest()},
              "controls_pin": controls_pin, "initial_states_pin": initial_pin,
              "elapsed_seconds": time.monotonic() - began,
              "resources": {"as": list(resource.getrlimit(resource.RLIMIT_AS)),
                            "cpu": list(resource.getrlimit(resource.RLIMIT_CPU)),
                            "fsize": list(resource.getrlimit(resource.RLIMIT_FSIZE)),
                            "affinity": sorted(os.sched_getaffinity(0))},
              "parameter_coverage_calibrated": False, "ordinary_owner_connected": False,
              "V1_algorithm_calls": 0, "native_calls": 0, "model_calls": 0, "H_calls": 0,
              "scope": "finite box implementation checks under the explicit coverage assumption"}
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
    root = Path(args.plan).resolve().parent
    need(Path(__file__).resolve() == root / "qualify_markov_box_v1.py", "qualifier path")
    need(plan["schema"] == "a053.markov-box.qualification-plan.v1", "box plan schema")
    return execute(plan, root, Path(plan["child_output"]))


if __name__ == "__main__":
    raise SystemExit(main())

