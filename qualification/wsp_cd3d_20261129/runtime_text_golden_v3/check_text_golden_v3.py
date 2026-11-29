"""Independent complete-output TEXT golden checker, source revision V3.

A new implementation after the local V2 file became unavailable. V1/V2 hashes
and their historical controls are not qualification of this source. Stdlib
only: no model/evaluator/NumPy/Torch import, forward pass, training or edit.
The execution driver independently authenticates actual native provenance.
"""
from __future__ import annotations

import argparse
import ast
import hashlib
import io
import json
import math
import os
from pathlib import Path
import stat
import struct
import sys
import tempfile
import zipfile

SCHEMA = "hepta.avtext.independent-text-golden-check.v3"
BASELINE_SIZE = 3202905
BASELINE_SHA = "b5c2ac69d52cf6deb92bec6876dc0b8d3f70755f98d5ef24676a82e25a744032"
CANDIDATE_SIZE = 94342
CANDIDATE_SHA = "a725bed0675092b43ee22ceb7d6fa0f77f9b6da33ba163424da7fc823f28e8bb"
PARENT_ARTIFACT_SHA = "255031c5ddab84733967a3dc595c6075dbfce0e4b1f912e50e03b311c466b94b"
PARENT_WORD_SHA = "b59040ed5105b9c3e74c8d16a8ca1e1f1d0fd645ed15cb912ac5a25cc2205eab"
CANDIDATE_WORD_SHA = "bc728ff4838e93d818dddd5d82cc502a6e8ec4338c63d55af18ed817f8ae8bc6"
TOKEN_SHA = "21571f8119c7b86f61a5d737a76da4fb18c6a9fc011dcb2be477fbf85cc5668e"
PRE_SHAPE = (72, 96)
EMBEDDING_SHAPE = (72, 256)
PRE_WORDS = 6912
EMBEDDING_WORDS = 18432
OUTPUT_BYTES = (PRE_WORDS + EMBEDDING_WORDS) * 4
PHASE_CAP = 262144
NPZ_CAP = 4194304
NPY_CAP = 524288
PRE_TOLERANCE = 0.0002
EMBEDDING_TOLERANCE = 0.00002
COUNTS = {"forward_attempts": 1, "forward_completed": 1, "linear_products": 114,
          "layer_ticks": 72, "group_updates": 82944, "sequence_presentations": 72,
          "gradient_steps": 0, "model_fits": 0}
EXPECTED_DURATION_CLOCK = (
    "std_instant_may_exclude_suspend; admission also checks CLOCK_BOOTTIME and original wall"
)


class Denied(ValueError):
    pass


def demand(condition, reason):
    if not condition:
        raise Denied(reason)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def is_sha(value):
    return type(value) is str and len(value) == 64 and all(c in "0123456789abcdef" for c in value)


def unique_json(raw):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            demand(key not in result, "duplicate JSON key")
            result[key] = value
        return result
    def invalid_constant(value):
        raise Denied("nonfinite JSON number: " + value)
    return json.loads(raw.decode("utf-8"), object_pairs_hook=unique, parse_constant=invalid_constant)


def exact_keys(value, expected, where):
    demand(type(value) is dict and set(value) == set(expected), where + " exact keys")


def finite_nonnegative(value):
    return type(value) in (int, float) and math.isfinite(value) and value >= 0


def read_pinned(path, expected_sha, cap, expected_size=None):
    demand(is_sha(expected_sha), "external SHA256 pin required")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    with os.fdopen(fd, "rb") as stream:
        before = os.fstat(stream.fileno())
        demand(stat.S_ISREG(before.st_mode) and 0 <= before.st_size <= cap, "bounded regular file required")
        if expected_size is not None:
            demand(before.st_size == expected_size, "pinned file length differs")
        raw = stream.read(cap + 1)
        after = os.fstat(stream.fileno())
    demand(len(raw) == before.st_size, "complete stable file required")
    demand((before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns)
           == (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns),
           "file changed during pinned read")
    demand(digest(raw) == expected_sha, "complete file SHA256 differs")
    return raw


def decode_npy(raw, expected_shape, expected_dtype):
    demand(type(raw) is bytes and len(raw) <= NPY_CAP and len(raw) >= 10, "bounded NPY member")
    demand(raw[:6] == b"\x93NUMPY", "NPY magic")
    version = tuple(raw[6:8])
    demand(version in ((1, 0), (2, 0), (3, 0)), "supported NPY version")
    prefix = 10 if version == (1, 0) else 12
    demand(len(raw) >= prefix, "NPY complete prefix")
    header_len = int.from_bytes(raw[8:prefix], "little")
    demand(0 < header_len <= 4096 and prefix + header_len <= len(raw), "NPY header cap")
    header = ast.literal_eval(raw[prefix:prefix + header_len].decode("utf-8"))
    exact_keys(header, ("descr", "fortran_order", "shape"), "NPY header")
    demand(header["descr"] == expected_dtype and header["fortran_order"] is False,
           "NPY exact dtype and C order")
    shape = header["shape"]
    demand(type(shape) is tuple and all(type(x) is int and x >= 0 for x in shape)
           and shape == expected_shape, "NPY exact shape")
    count = math.prod(shape)
    demand(expected_dtype in ("<f4", "<i8"), "closed NPY numeric types")
    width = 4 if expected_dtype == "<f4" else 8
    payload = raw[prefix + header_len:]
    demand(len(payload) == count * width, "NPY exact complete payload, no suffix")
    code = "f" if expected_dtype == "<f4" else "q"
    values = struct.unpack("<" + str(count) + code, payload)
    if expected_dtype == "<f4":
        demand(all(math.isfinite(x) for x in values), "finite complete NPY array")
    return {"values": values, "payload_sha256": digest(payload),
            "shape": shape, "dtype": expected_dtype, "payload_bytes": len(payload)}


def decode_npz(raw, selected, expected_names):
    demand(len(raw) <= NPZ_CAP, "NPZ cap")
    result = {}
    with zipfile.ZipFile(io.BytesIO(raw), "r") as archive:
        entries = archive.infolist()
        names = [entry.filename for entry in entries]
        demand(len(names) == len(set(names)) and set(names) == set(expected_names),
               "exact NPZ member directory without duplicates")
        for name, (shape, dtype) in selected.items():
            entry = archive.getinfo(name)
            demand(not entry.is_dir() and not entry.flag_bits & 1
                   and entry.compress_type in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED)
                   and 0 <= entry.file_size <= NPY_CAP, "bounded numeric NPZ member")
            # read() checks the member CRC; only these already-observed arrays are decoded.
            member = archive.read(entry)
            demand(len(member) == entry.file_size, "complete NPZ member")
            result[name[:-4]] = decode_npy(member, shape, dtype)
    return result


def load_goldens(baseline_path, candidate_path=None):
    baseline_raw = read_pinned(baseline_path, BASELINE_SHA, NPZ_CAP, BASELINE_SIZE)
    selected = {"tokens.npy": ((72, 12), "<i8"),
                "pre.npy": (PRE_SHAPE, "<f4"),
                "reference_pre.npy": (PRE_SHAPE, "<f4"),
                "embedding.npy": (EMBEDDING_SHAPE, "<f4"),
                "reference_embedding.npy": (EMBEDDING_SHAPE, "<f4")}
    names = set(selected)
    names.update("layer" + str(i) + "_state.npy" for i in range(6))
    names.update("layer" + str(i) + "_hidden.npy" for i in range(6))
    baseline = decode_npz(baseline_raw, selected, names)
    tokens = baseline["tokens"]
    demand(tokens["payload_sha256"] == TOKEN_SHA
           and all(0 <= value < 60 for value in tokens["values"]), "original token cohort differs")
    result = {"baseline": baseline, "candidate": None,
              "baseline_npz_sha256": BASELINE_SHA, "candidate_npz_sha256": None,
              "decoded_f32_values": 2 * (PRE_WORDS + EMBEDDING_WORDS),
              "decoded_i64_values": 864}
    if candidate_path is not None:
        raw = read_pinned(candidate_path, CANDIDATE_SHA, NPZ_CAP, CANDIDATE_SIZE)
        result["candidate"] = decode_npz(
            raw, {"pre.npy": (PRE_SHAPE, "<f4"),
                  "embedding.npy": (EMBEDDING_SHAPE, "<f4")},
            ("pre.npy", "embedding.npy"))
        result["candidate_npz_sha256"] = CANDIDATE_SHA
        result["decoded_f32_values"] += PRE_WORDS + EMBEDDING_WORDS
    return result


def validate_function(value, role):
    exact_keys(value, ("schema", "artifact_sha256", "tensor_words_sha256", "graph",
                      "request_route", "initial_state_contract", "input_i64_sha256",
                      "evaluator_source_sha256"), "function capsule")
    original = role in ("parent", "restored")
    demand(value["schema"] == "hepta.avtext.fixed-text-function.v1"
           and is_sha(value["artifact_sha256"])
           and is_sha(value["evaluator_source_sha256"])
           and value["tensor_words_sha256"] == (PARENT_WORD_SHA if original else CANDIDATE_WORD_SHA)
           and value["graph"] == ("original_active" if original else "conditional_zero_shift_predictive")
           and value["request_route"] == "explicit_fixed_text_72x12_v1"
           and value["initial_state_contract"] == "fixed_law_reset_step0_twelve_ticks_no_live_state_v1"
           and value["input_i64_sha256"] == TOKEN_SHA, "closed function/graph/route/reset/input identity")
    if original:
        demand(value["artifact_sha256"] == PARENT_ARTIFACT_SHA, "original parent artifact identity")
    else:
        demand(value["artifact_sha256"] != PARENT_ARTIFACT_SHA, "candidate artifact must differ")


def decode_phase(raw, expected_role):
    demand(expected_role in ("parent", "candidate", "restored"), "known exact phase role")
    demand(type(raw) is bytes and 0 < len(raw) <= PHASE_CAP, "complete bounded phase JSON")
    phase = unique_json(raw)
    exact_keys(phase, ("schema", "journal_id", "plan_sha256", "attempt_sha256", "phase",
                       "completed", "within_original_deadline", "observation", "error",
                       "wall_seconds", "reported_duration_clock", "optimizer_steps",
                       "phase_replay_allowed"), "phase")
    demand(phase["schema"] == "hepta.avtext-derived.phase-result.v1"
           and phase["phase"] == expected_role
           and all(is_sha(phase[x]) for x in ("journal_id", "plan_sha256", "attempt_sha256"))
           and phase["completed"] is True and phase["within_original_deadline"] is True
           and phase["error"] is None and phase["phase_replay_allowed"] is False
           and type(phase["optimizer_steps"]) is int and phase["optimizer_steps"] == 0
           and finite_nonnegative(phase["wall_seconds"])
           and phase["reported_duration_clock"] == EXPECTED_DURATION_CLOCK,
           "complete original-window phase identity")
    observation = phase["observation"]
    exact_keys(observation, ("schema", "function", "pre_words", "embedding_words", "output_sha256",
                            "output_bytes", "output_hex", "wall_seconds", "counts", "scope"),
               "observation")
    validate_function(observation["function"], expected_role)
    for key, expected in (("pre_words", PRE_WORDS), ("embedding_words", EMBEDDING_WORDS),
                          ("output_bytes", OUTPUT_BYTES)):
        demand(type(observation[key]) is int and observation[key] == expected, "full output extent")
    exact_keys(observation["counts"], COUNTS, "counts")
    demand(all(type(observation["counts"][key]) is int and observation["counts"][key] == value
               for key, value in COUNTS.items()), "exact complete forward counters")
    encoded = observation["output_hex"]
    demand(type(encoded) is str and len(encoded) == OUTPUT_BYTES * 2
           and all(c in "0123456789abcdef" for c in encoded), "complete canonical output hex")
    output = bytes.fromhex(encoded)
    demand(observation["schema"] == "hepta.avtext.fixed-text-observation.v1"
           and is_sha(observation["output_sha256"])
           and observation["output_sha256"] == digest(output)
           and finite_nonnegative(observation["wall_seconds"])
           and type(observation["scope"]) is str and len(observation["scope"]) <= 512,
           "complete observation identity")
    words = struct.unpack("<" + str(PRE_WORDS + EMBEDDING_WORDS) + "f", output)
    demand(all(math.isfinite(x) for x in words), "finite complete native output")
    return {"record": phase, "raw_sha256": digest(raw), "output": output,
            "pre": words[:PRE_WORDS], "embedding": words[PRE_WORDS:]}


def validate_single(phase, role, expected):
    demand(role in ("parent", "restored"), "single-phase role must be OriginalActive parent or restored")
    exact_keys(expected, ("journal_id", "plan_sha256", "attempt_sha256", "evaluator_source_sha256"),
               "external original identity")
    demand(all(is_sha(x) for x in expected.values()), "complete external original SHA pins")
    demand(phase["record"]["phase"] == role, "single-phase exact role")
    for key in ("journal_id", "plan_sha256", "attempt_sha256"):
        demand(phase["record"][key] == expected[key], "external original " + key + " differs")
    demand(phase["record"]["observation"]["function"]["evaluator_source_sha256"]
           == expected["evaluator_source_sha256"], "external evaluator source differs")


def comparison(name, observed, expected, tolerance):
    demand(len(observed) == len(expected) and len(observed) in (PRE_WORDS, EMBEDDING_WORDS),
           "full comparison dimensions")
    maximum = 0.0
    worst = 0
    exceeded = 0
    for i, (actual, golden) in enumerate(zip(observed, expected)):
        demand(math.isfinite(actual) and math.isfinite(golden), "finite comparison")
        delta = abs(actual - golden)
        if delta > maximum:
            maximum, worst = delta, i
        exceeded += int(delta > tolerance)
    return {"name": name, "compared_values": len(observed), "maximum_absolute_difference": maximum,
            "worst_flat_index": worst, "absolute_tolerance": tolerance,
            "values_exceeding_tolerance": exceeded, "passed": exceeded == 0}


def against_original(phase, baseline, role):
    return [
        comparison(role + "_pre_vs_numpy", phase["pre"], baseline["pre"]["values"], PRE_TOLERANCE),
        comparison(role + "_embedding_vs_numpy", phase["embedding"], baseline["embedding"]["values"],
                   EMBEDDING_TOLERANCE),
        comparison(role + "_pre_vs_historical", phase["pre"], baseline["reference_pre"]["values"],
                   PRE_TOLERANCE),
        comparison(role + "_embedding_vs_historical", phase["embedding"],
                   baseline["reference_embedding"]["values"], EMBEDDING_TOLERANCE),
    ]


def compare_triple(phases, goldens):
    parent, candidate, restored = (phases[name] for name in ("parent", "candidate", "restored"))
    for key in ("journal_id", "plan_sha256", "attempt_sha256"):
        demand(len({p["record"][key] for p in phases.values()}) == 1,
               "no cross-intent phase stitching: " + key)
    demand(len({p["record"]["observation"]["function"]["evaluator_source_sha256"]
                for p in phases.values()}) == 1, "same exact evaluator source required")
    demand(parent["record"]["observation"]["function"] == restored["record"]["observation"]["function"],
           "complete original function must be restored")
    comparisons = against_original(parent, goldens["baseline"], "parent")
    comparisons.extend([
        comparison("candidate_pre_vs_derived_numpy", candidate["pre"],
                   goldens["candidate"]["pre"]["values"], PRE_TOLERANCE),
        comparison("candidate_embedding_vs_derived_numpy", candidate["embedding"],
                   goldens["candidate"]["embedding"]["values"], EMBEDDING_TOLERANCE),
    ])
    comparisons.extend(against_original(restored, goldens["baseline"], "restored"))
    identical = parent["output"] == restored["output"]
    return comparisons, identical


def common_result():
    return {"schema": SCHEMA, "passed": False, "status": None,
            "new_model_forwards": 0, "training_steps": 0, "checkpoint_mutations": 0,
            "source_authenticated_by_numeric_checker": False,
            "native_driver_provenance_verification_required": True,
            "held_out_quality_or_profit_claimed": False,
            "scope": "Complete already-observed fixed TEXT outputs; no new model execution or quality gain."}


def synthetic_phase(role, output=None):
    if output is None:
        output = struct.pack("<" + str(PRE_WORDS + EMBEDDING_WORDS) + "f",
                             *(((i % 31) - 15) / 32 for i in range(PRE_WORDS + EMBEDDING_WORDS)))
    original = role in ("parent", "restored")
    function = {"schema": "hepta.avtext.fixed-text-function.v1",
                "artifact_sha256": PARENT_ARTIFACT_SHA if original else "d" * 64,
                "tensor_words_sha256": PARENT_WORD_SHA if original else CANDIDATE_WORD_SHA,
                "graph": "original_active" if original else "conditional_zero_shift_predictive",
                "request_route": "explicit_fixed_text_72x12_v1",
                "initial_state_contract": "fixed_law_reset_step0_twelve_ticks_no_live_state_v1",
                "input_i64_sha256": TOKEN_SHA, "evaluator_source_sha256": "e" * 64}
    return {"schema": "hepta.avtext-derived.phase-result.v1", "journal_id": "1" * 64,
            "plan_sha256": "2" * 64, "attempt_sha256": "3" * 64, "phase": role,
            "completed": True, "within_original_deadline": True, "error": None,
            "wall_seconds": 0.01, "reported_duration_clock": EXPECTED_DURATION_CLOCK,
            "optimizer_steps": 0, "phase_replay_allowed": False,
            "observation": {"schema": "hepta.avtext.fixed-text-observation.v1", "function": function,
                            "pre_words": PRE_WORDS, "embedding_words": EMBEDDING_WORDS,
                            "output_sha256": digest(output), "output_bytes": len(output),
                            "output_hex": output.hex(), "wall_seconds": 0.001,
                            "counts": dict(COUNTS), "scope": "synthetic source control only"}}


def synthetic_npy(shape, dtype, payload, fortran=False):
    header = repr({"descr": dtype, "fortran_order": fortran, "shape": shape}).encode("ascii") + b"\n"
    return b"\x93NUMPY\x01\x00" + struct.pack("<H", len(header)) + header + payload


def source_controls():
    """Controls for this new V3 implementation; no old checker invocation."""
    checks = []
    def check(name, function):
        function()
        checks.append({"name": name, "passed": True})
    def rejects(name, function):
        try:
            function()
        except (Denied, ValueError, SyntaxError, TypeError):
            checks.append({"name": name, "passed": True})
            return
        raise Denied("negative control accepted: " + name)
    def encoded(record):
        return json.dumps(record, sort_keys=True, separators=(",", ":")).encode()
    phases = {role: decode_phase(encoded(synthetic_phase(role)), role)
              for role in ("parent", "candidate", "restored")}
    parent = phases["parent"]
    original = {key: {"values": parent["pre" if key.endswith("pre") else "embedding"]}
                for key in ("pre", "embedding", "reference_pre", "reference_embedding")}
    goldens = {"baseline": original,
               "candidate": {"pre": {"values": parent["pre"]},
                             "embedding": {"values": parent["embedding"]}}}
    def positive_triple():
        comparisons, same = compare_triple(phases, goldens)
        demand(same and len(comparisons) == 10 and all(x["passed"] for x in comparisons),
               "synthetic full-triple control")
        demand(sum(x["compared_values"] for x in comparisons) == 5 * (PRE_WORDS + EMBEDDING_WORDS),
               "complete triple scalar count")
    check("complete_same_intent_triple_all_values", positive_triple)
    expected = {"journal_id": "1" * 64, "plan_sha256": "2" * 64,
                "attempt_sha256": "3" * 64, "evaluator_source_sha256": "e" * 64}
    for role in ("parent", "restored"):
        check("single_" + role + "_full_original_pins",
              lambda role=role: validate_single(phases[role], role, expected))
    rejects("single_candidate_role_forbidden",
            lambda: validate_single(phases["candidate"], "candidate", expected))
    for key in expected:
        bad = dict(expected, **{key: "f" * 64})
        rejects("single_foreign_" + key,
                lambda bad=bad: validate_single(parent, "parent", bad))
    changed = synthetic_phase("candidate")
    changed["attempt_sha256"] = "4" * 64
    foreign = dict(phases, candidate=decode_phase(encoded(changed), "candidate"))
    rejects("no_cross_intent_triple_stitching", lambda: compare_triple(foreign, goldens))
    changed = synthetic_phase("parent")
    changed["observation"]["output_hex"] = changed["observation"]["output_hex"][:-8]
    rejects("complete_output_cannot_be_truncated", lambda: decode_phase(encoded(changed), "parent"))
    changed = synthetic_phase("parent")
    changed["observation"]["counts"]["forward_attempts"] = True
    rejects("boolean_cannot_impersonate_integer_counter",
            lambda: decode_phase(encoded(changed), "parent"))
    changed = synthetic_phase("parent")
    changed["observation"]["function"]["graph"] = "conditional_zero_shift_predictive"
    rejects("wrong_original_graph", lambda: decode_phase(encoded(changed), "parent"))
    nonfinite = bytearray(parent["output"])
    nonfinite[:4] = struct.pack("<f", float("nan"))
    rejects("nonfinite_native_output",
            lambda: decode_phase(encoded(synthetic_phase("parent", bytes(nonfinite))), "parent"))
    rejects("duplicate_json_key", lambda: unique_json(b'{"x":1,"x":2}'))
    payload = struct.pack("<" + str(PRE_WORDS) + "f", *parent["pre"])
    good_npy = synthetic_npy(PRE_SHAPE, "<f4", payload)
    check("complete_float32_npy_format",
          lambda: demand(decode_npy(good_npy, PRE_SHAPE, "<f4")["values"] == parent["pre"],
                         "NPY full payload decoding"))
    rejects("npy_wrong_shape", lambda: decode_npy(good_npy, (96, 72), "<f4"))
    rejects("npy_fortran_order",
            lambda: decode_npy(synthetic_npy(PRE_SHAPE, "<f4", payload, True), PRE_SHAPE, "<f4"))
    rejects("npy_payload_suffix", lambda: decode_npy(good_npy + b"\x00", PRE_SHAPE, "<f4"))
    changed_values = list(parent["pre"])
    changed_values[-1] += 0.001
    check("last_value_outside_tolerance_is_detected",
          lambda: demand(not comparison("last_value", changed_values, parent["pre"],
                                        PRE_TOLERANCE)["passed"], "all values compared"))
    return checks


def write_new_json(path, value):
    raw = (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    demand(len(raw) <= 131072, "bounded checker result")
    destination = Path(path)
    # Publish by an exclusive hard link after fsync; an existing result is never overwritten.
    fd, temporary = tempfile.mkstemp(prefix=".golden-v3-", dir=destination.parent)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        os.link(temporary, destination, follow_symlinks=False)
        os.unlink(temporary)
        directory = os.open(destination.parent, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(directory)
        finally:
            os.close(directory)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--self-test", action="store_true")
    modes.add_argument("--single-phase-controls", action="store_true")
    modes.add_argument("--qualify-goldens", action="store_true")
    modes.add_argument("--single-phase-role", choices=("parent", "restored"))
    for name in ("baseline-npz", "candidate-npz", "parent-phase", "parent-sha256",
                 "candidate-phase", "candidate-sha256", "restored-phase", "restored-sha256",
                 "single-phase", "single-phase-sha256", "expected-journal-id",
                 "expected-plan-sha256", "expected-attempt-sha256",
                 "expected-evaluator-source-sha256"):
        parser.add_argument("--" + name)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    result = common_result()
    try:
        triple_names = ("parent_phase", "parent_sha256", "candidate_phase", "candidate_sha256",
                        "restored_phase", "restored_sha256")
        single_names = ("single_phase", "single_phase_sha256", "expected_journal_id",
                        "expected_plan_sha256", "expected_attempt_sha256",
                        "expected_evaluator_source_sha256")
        if args.self_test or args.single_phase_controls or args.qualify_goldens:
            demand(not any(getattr(args, x) for x in triple_names + single_names),
                   "source controls forbid phase inputs")
            if not args.qualify_goldens:
                demand(args.baseline_npz is None and args.candidate_npz is None,
                       "pure source controls forbid actual golden inputs")
            checks = source_controls()
            result.update(mode="new_v3_source_controls", controls=checks, control_count=len(checks),
                          decoded_actual_phase_count=0, passed=True,
                          status="PASS_NEW_V3_SOURCE_CONTROLS_ONLY")
            if args.qualify_goldens:
                demand(args.baseline_npz and args.candidate_npz, "both pinned original NPZs required")
                goldens = load_goldens(args.baseline_npz, args.candidate_npz)
                result.update(mode="new_v3_controls_and_pinned_golden_format",
                              status="PASS_NEW_V3_CONTROLS_AND_PINNED_GOLDEN_FORMAT",
                              baseline_npz_sha256=BASELINE_SHA, candidate_npz_sha256=CANDIDATE_SHA,
                              decoded_golden_f32_values=goldens["decoded_f32_values"],
                              decoded_golden_i64_values=goldens["decoded_i64_values"],
                              original_token_i64_sha256=TOKEN_SHA)
        elif args.single_phase_role:
            demand(args.baseline_npz and args.candidate_npz is None
                   and all(getattr(args, x) for x in single_names)
                   and not any(getattr(args, x) for x in triple_names),
                   "complete single-original-phase arguments required")
            role = args.single_phase_role
            raw = read_pinned(args.single_phase, args.single_phase_sha256, PHASE_CAP)
            phase = decode_phase(raw, role)
            expected = {"journal_id": args.expected_journal_id,
                        "plan_sha256": args.expected_plan_sha256,
                        "attempt_sha256": args.expected_attempt_sha256,
                        "evaluator_source_sha256": args.expected_evaluator_source_sha256}
            validate_single(phase, role, expected)
            goldens = load_goldens(args.baseline_npz)
            comparisons = against_original(phase, goldens["baseline"], role)
            passed = all(x["passed"] for x in comparisons)
            result.update(mode="single_original_phase", role=role, expected_original_identity=expected,
                          phase_sha256=phase["raw_sha256"], baseline_npz_sha256=BASELINE_SHA,
                          comparisons=comparisons, passed=passed,
                          decoded_actual_phase_count=1,
                          scalar_comparisons=sum(x["compared_values"] for x in comparisons),
                          status="PASS_SINGLE_ORIGINAL_TEXT_GOLDEN_PARITY" if passed
                                 else "FAIL_SINGLE_ORIGINAL_TEXT_GOLDEN_PARITY")
        else:
            demand(args.baseline_npz and args.candidate_npz
                   and all(getattr(args, x) for x in triple_names)
                   and not any(getattr(args, x) for x in single_names),
                   "complete same-intent triple arguments required")
            phases = {role: decode_phase(read_pinned(
                getattr(args, role + "_phase"), getattr(args, role + "_sha256"), PHASE_CAP), role)
                for role in ("parent", "candidate", "restored")}
            goldens = load_goldens(args.baseline_npz, args.candidate_npz)
            comparisons, identical = compare_triple(phases, goldens)
            passed = identical and all(x["passed"] for x in comparisons)
            parent = phases["parent"]["record"]
            result.update(mode="same_intent_triple", journal_id=parent["journal_id"],
                          plan_sha256=parent["plan_sha256"], attempt_sha256=parent["attempt_sha256"],
                          phase_sha256={key: value["raw_sha256"] for key, value in phases.items()},
                          baseline_npz_sha256=BASELINE_SHA, candidate_npz_sha256=CANDIDATE_SHA,
                          comparisons=comparisons, restored_output_bit_identical=identical,
                          decoded_actual_phase_count=3,
                          scalar_comparisons=sum(x["compared_values"] for x in comparisons),
                          passed=passed, status="PASS_FULL_TEXT_GOLDEN_PARITY" if passed
                                               else "FAIL_FULL_TEXT_GOLDEN_PARITY")
    except (Denied, ValueError, TypeError, KeyError, OSError, SyntaxError, struct.error,
            zipfile.BadZipFile, OverflowError, RecursionError) as exc:
        result.update(passed=False, status="DENY_INPUT_OR_NUMERIC_FORMAT", error=str(exc)[:2000])
    write_new_json(args.output, result)
    print(json.dumps({"schema": SCHEMA, "passed": result["passed"], "status": result["status"]},
                     sort_keys=True))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
