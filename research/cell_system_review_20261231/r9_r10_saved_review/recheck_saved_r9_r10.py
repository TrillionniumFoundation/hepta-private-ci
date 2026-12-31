#!/usr/bin/env python3
"""Recheck frozen R9/R10 saved results using only bytes and exact arithmetic.

Never imports upstream compilers/solvers. Published field hex is checked against
the saved receipt; this script does not claim to open the original binary files.
"""
import argparse
import ast
from datetime import datetime, timezone
from fractions import Fraction as F
import hashlib
from itertools import product
import json
from pathlib import Path
import sys
import time
from uuid import UUID

CUTOFF = "e5f6da5ac7034e53327618f78b5b4ba0e2cc4abf"
EXEC_SOURCE = "b508b6d24e9c84212f4b894fddcac2b29e5eed1b"
R8_SOURCE = "9927af0c2d28224a120741e2a7822b918aac02b0"
R9 = "coupled_stationary_field_20261230_r9"
R10 = "physical_clock_edit_20261230_r10"
CORE_SHA = "d5e8992422d0bdad726da7334942d332e6c18a6326fd8fd2a5fd2bc3b7e9bfcc"
QUALIFIER_SHA = "9369efc83531202a68db9caaea82f535e28aa329846fd6f23066ef286d83cce9"
FIELD_SHA = "46ec4550742de460dd28689e6c20b4f00cb79047e107956005bd9dfc71d195f6"
PINS = {
    "R8_RESULTS.json": (98314, "e91ef9af57a940bf6dad078c09d6ec3729c198306b12b855fa16c480491d053d", "bae5efd62912680574d5bdd0abd446cf99350b4d"),
    R9 + "/compile_fields.py": (12842, "95604a7372aed202d00fecc6be15937b025d8c37cf6fcc738d0a43949d2adebd", "89e391fa2d05677f78f8977e5766be2a86483de3"),
    R9 + "/run_v1/output/RESULTS.json": (23045, "10cf7ce6b450a25800deed4bf708e91034046f23ca7a761699245c2477cc99eb", "6029b76720b68a1973e79d110a6d602456ac0397"),
    R9 + "/run_v1/receipt/EXECUTION_RECEIPT.json": (2643, "1bb3ba34052fe1761aca0cc4d3510732e1238518ac037307a8ef34b38865507e", "d7f15a18588960dcddebbac78ac4201800f9558b"),
    R10 + "/compile_clock.py": (9455, "9de4bd7eeb8d20af325681f1fc88d1fbd951468ec223bf5605bd43a83e9a7f4c", "3eea49891f62bdfdf2e9a831b377b7391b4b2857"),
    R10 + "/run_v1/output/RESULTS.json": (26875, "9dbea8b2b652b7ac3d771506671ed05b1cf22d56ca09b06dd13b9709a9457672", "f95710fb1280f790d0aece7e8ac754b9207be0a5"),
    R10 + "/run_v1/receipt/EXECUTION_RECEIPT.json": (2638, "a3b096efbaf98cbe2e36f4321ecea3cce0f9e010ae626e46e2b4339e1bb0a5ca", "77c278fe69c191b84f7c0ae07c15950bc08f0142"),
    "run_saved.py": (4466, "c1a016e585e0a6d2bdd56c398f3dfda770d722ee290b8d58aa29245c35db22d7", "aaeb49358990aabccb4540ce1311b68d4939cb3b"),
}
CHECKS = []
A, H, M, LO, HI, TARGET = F(17, 20), F(1, 5), F(201, 1000), F(1, 4), F(7, 10), F(1, 2)
INTENDED_W = ((F(0), F(1, 500)), (F(-3, 2000), F(0)))
RATE_BOX = ((LO-M)/(A+H*(LO-M)), (HI+M)/(A+H*(HI+M)))
LIPSCHITZ = A*(LO+M)**2/((LO-M)**2*(A+H*(LO+M))**2)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def blob(raw):
    return hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()


def check(name, condition):
    CHECKS.append({"name": name, "passed": bool(condition)})
    if not condition:
        raise AssertionError(name)


def rational(value):
    if isinstance(value, (tuple, list)):
        return tuple(rational(x) for x in value)
    return F(value)


def eq(name, actual, expected):
    check(name, rational(actual) == rational(expected))


def wire(value):
    if isinstance(value, F):
        return str(value)
    if isinstance(value, dict):
        return {k: wire(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [wire(x) for x in value]
    return value


def power2(exponent):
    return F(1 << exponent) if exponent >= 0 else F(1, 1 << -exponent)


def round_even(value):
    whole, rem = divmod(value.numerator, value.denominator)
    twice = 2*rem
    return whole + int(twice > value.denominator or
                       (twice == value.denominator and whole % 2 == 1))


def encode_ieee(value, kind):
    """Independent integer/Fraction nearest-even encoding, including subnormals."""
    eb, fb, size = (11, 52, 8) if kind == "F64" else (8, 23, 4)
    sign = int(value < 0)
    value = abs(value)
    if value == 0:
        return bytes(size)
    bias = (1 << (eb-1))-1
    exponent = value.numerator.bit_length()-value.denominator.bit_length()
    if value < power2(exponent):
        exponent -= 1
    if exponent < 1-bias:
        significand = round_even(value/power2(1-bias-fb))
        exp_bits, fraction = (0, significand)
        if significand == 1 << fb:
            exp_bits, fraction = 1, 0
    else:
        significand = round_even(value/power2(exponent-fb))
        if significand == 1 << (fb+1):
            significand //= 2
            exponent += 1
        if exponent > bias:
            raise ValueError("Non-finite IEEE result is outside this audit")
        exp_bits, fraction = exponent+bias, significand-(1 << fb)
    bits = (sign << (eb+fb)) | (exp_bits << fb) | fraction
    return bits.to_bytes(size, "little")


def decode_ieee(raw, kind):
    eb, fb, size = (11, 52, 8) if kind == "F64" else (8, 23, 4)
    if len(raw) != size:
        raise ValueError("IEEE width")
    bits = int.from_bytes(raw, "little")
    exponent = (bits >> fb) & ((1 << eb)-1)
    if exponent == (1 << eb)-1:
        raise ValueError("Non-finite saved field")
    significand = bits & ((1 << fb)-1)
    bias = (1 << (eb-1))-1
    if exponent:
        significand += 1 << fb
    value = F(significand)*power2((exponent or 1)-bias-fb)
    return -value if bits >> (eb+fb) else value


def compiled_bytes(ideal, kind, label):
    # The upstream operation is Fraction -> binary64 carrier -> final format.
    carrier = [decode_ieee(encode_ieee(x, "F64"), "F64") for x in ideal]
    expected = b"".join(encode_ieee(x, kind) for x in carrier)
    direct = b"".join(encode_ieee(x, kind) for x in ideal)
    check(label + ".no_double_rounding_difference_for_these_fields", expected == direct)
    return expected


def record_files(receipt):
    rows = receipt["files"]
    keys = [(x["root"], x["path"]) for x in rows]
    check(receipt["kind"] + ".unique_manifest_keys", len(set(keys)) == len(keys))
    return dict(zip(keys, rows))


def manifest_bytes(label, entries, name, raw):
    item = entries[("output", name)]
    check(label + ".manifest_size." + name, item["bytes"] == len(raw))
    check(label + ".manifest_sha." + name, item["sha256"] == sha(raw))


def saved_field(label, item, entries, expected, kind):
    raw = bytes.fromhex(item["bytes_hex"])
    check(label + ".expected_exact_conversion_bytes", raw == expected)
    check(label + ".byte_count", item["bytes"] == len(raw) == item["readback_bytes"])
    check(label + ".saved_readback_hash", sha(raw) == item["sha256"] == item["readback_sha256"])
    size = 8 if kind == "F64" else 4
    decoded = tuple(decode_ieee(raw[i:i+size], kind) for i in range(0, len(raw), size))
    eq(label + ".decoded_fields", item["exact_decoded_fields"], decoded)
    manifest_bytes(label, entries, item["file"], raw)
    return decoded, raw


def load_inputs(root, result):
    raw = {}
    for path, (size, digest, git_blob) in PINS.items():
        data = (root/path).read_bytes()
        check(path + ".size", len(data) == size)
        check(path + ".sha256", sha(data) == digest)
        check(path + ".git_blob", blob(data) == git_blob)
        raw[path] = data
    result["input_identities"] = [
        {"path": p, "bytes": len(b), "sha256": sha(b), "git_blob": blob(b)}
        for p, b in raw.items()]
    return raw


def bind_r8(record):
    check("r8.successful_fixed_identity", record["execution_id"] == "hcsn-stationary-rate-r8-20261230-v1"
          and record["source_commit"] == R8_SOURCE and record["status"] == "completed"
          and record["accepted"] is True and record["field_sha256"] == FIELD_SHA)
    check("r8.all_eight_saved_checks", len(record["checks"]) == 8 and all(x is True for x in record["checks"].values()))
    check("r8.closed_saved_journal", record["journal"]["closed"] is True)
    before, after = record["source_sha256_before"], record["source_sha256_after"]
    check("r8.source_set_size", len(before) == len(after) == 12)
    for name in before:
        check("r8.recorded_source_before_after." + name, before[name] == after[name])
    for name, digest in (("rate_core.py", CORE_SHA), ("qualify.py", QUALIFIER_SHA)):
        check("r8.pinned_source." + name, [v for p, v in before.items() if Path(p).name == name] == [digest])
    bound = {}
    roots = record["root_iterations"]
    qualified = [x for x in roots if x.get("accepted_for_f64") is True]
    check("r8.f64_unique_last_root", len(qualified) == 1 and qualified[0] is roots[-1])
    for kind in ("F64", "F32"):
        label = "r8." + kind
        item = record["f64_field" if kind == "F64" else "f32_field"]
        raw = bytes.fromhex(item["bytes_hex"])
        c = decode_ieee(raw, kind)
        check(label + ".scalar_sha", sha(raw) == item["sha256"])
        eq(label + ".scalar_c", item["c"], c)
        query = qualified[0]["query"] if kind == "F64" else item["query"]
        if kind == "F64":
            check(label + ".no_repeated_solve", item["repeated_solve"] is False)
            eq(label + ".written_rate_query", item["ideal_rate_interval"], query["ideal_rate_interval"])
        else:
            check(label + ".qualified_actual_f32_query", item["qualified"] is True)
        eq(label + ".query_c", query["c"], c)
        eq(label + ".query_reset", query["x"], A)
        mean, rate = rational(query["ideal_mean_interval"]), rational(query["ideal_rate_interval"])
        check(label + ".positive_ordered_mean", 0 < mean[0] <= mean[1])
        eq(label + ".mean_rate_reciprocal", rate, (1/(H+mean[1]), 1/(H+mean[0])))
        error = max(abs(v-TARGET) for v in rate)
        eq(label + ".original_target_error", item["ideal_target_error"], error)
        check(label + ".original_input_gate", error <= (F(1, 10**10) if kind == "F64" else F(1, 10**7)))
        check(label + ".reference_drive_inside_box", LO <= -c <= HI)
        bound[kind] = {"c": c, "raw": raw, "sha": item["sha256"], "mean": mean, "rate": rate, "error": error}
    return bound


def common_run(directory, compiler, raw, result):
    data_path = directory + "/run_v1/output/RESULTS.json"
    receipt_path = directory + "/run_v1/receipt/EXECUTION_RECEIPT.json"
    data, receipt = json.loads(raw[data_path]), json.loads(raw[receipt_path])
    label = directory
    check(label + ".source_before_after", data["source_sha256_before"] == data["source_sha256_after"] == sha(raw[directory+"/"+compiler]))
    check(label + ".r8_before_after", data["r8_results_sha256"] == data["r8_results_sha256_after"] == sha(raw["R8_RESULTS.json"]))
    check(label + ".fixed_r8_source_and_field", data["r8_source_commit"] == R8_SOURCE and data["field_sha256"] == FIELD_SHA)
    check(label + ".receipt_result_identity", receipt["result_execution_id"] == data["execution_id"]
          and receipt["result_sha256"] == sha(raw[data_path]))
    for key, value in (("execution_id", receipt["execution_id"]), ("result_execution_id", data["execution_id"])):
        check(label + ".uuid." + key, str(UUID(value)) == value)
    check(label + ".wrapper_uuid_is_not_result_uuid", receipt["execution_id"] != data["execution_id"])
    check(label + ".runner_identity", receipt["runner_sha256"] == sha(raw["run_saved.py"]))
    check(label + ".fixed_execution_source", receipt["source_commit"] == EXEC_SOURCE)
    check(label + ".one_recorded_successful_attempt", receipt["execution_attempts"] == 1
          and receipt["exit_code"] == receipt["runner_final_exit_code"] == 0
          and receipt["source_inputs_unchanged"] is True)
    check(label + ".successful_result", data["accepted"] is True and data["status"] == "completed" and receipt["result_accepted"] is True)
    check(label + ".local_saved_arithmetic_only", receipt["provider"] == "local_saved_data_arithmetic"
          and receipt["adopted_by_runtime"] is False and data["adopted_by_runtime"] is False)
    for objname, obj in (("receipt", receipt), ("result", data)):
        for key, value in obj.items():
            if key.startswith("new_"):
                check(label + "." + objname + "." + key, value == 0)
    check(label + ".two_fixed_formats", [x["format"] for x in data["formats"]] == ["F64", "F32"])
    entries = record_files(receipt)
    manifest_bytes(label, entries, "RESULTS.json", raw[data_path])
    check(label + ".saved_resource_contract", receipt["resource_limits"] == {
        "single_process": True, "cpu_affinity": [0], "rlimit_as_bytes": [268435456, 268435456],
        "rlimit_cpu_seconds": [20, 25], "rlimit_fsize_bytes": [16777216, 16777216]})
    timing = data.get("elapsed_seconds_before_final_serialization", data.get("seconds_before_final_serialization"))
    check(label + ".recorded_timing_order", 0 <= timing <= receipt["elapsed_seconds"])
    check(label + ".recorded_rusage_nonnegative", all(v >= 0 for v in receipt["rusage"].values()))
    result["original_execution_records"].append({
        "kind": receipt["kind"], "wrapper_execution_id": receipt["execution_id"],
        "result_execution_id": data["execution_id"], "provider": receipt["provider"],
        "compiler_window_seconds": timing, "wrapper_window_seconds": receipt["elapsed_seconds"],
        "process_cumulative_rusage": receipt["rusage"], "resource_limits": receipt["resource_limits"],
        "configuration_sha256_recorded_not_rehashed": receipt["config_sha256"],
        "other_manifest_members_not_opened": [x for x in receipt["files"]
            if x["path"] not in {"RESULTS.json"} and not x["path"].endswith(".bin")]})
    return data, entries


def r9_check(data, entries, bound, result):
    contract = data["contract"]
    eq("r9.contract.drive_box", contract["drift_box"], (LO, HI))
    eq("r9.contract.field_bound", contract["field_bound"], M)
    eq("r9.contract.rate_box", contract["rate_box"], RATE_BOX)
    eq("r9.contract.lipschitz", contract["lipschitz"], LIPSCHITZ)
    eq("r9.contract.intended_W", contract["intended_W"], INTENDED_W)
    norm = max(sum(map(abs, row)) for row in INTENDED_W)
    radius = max(abs(x-TARGET) for x in RATE_BOX)
    bracket = (F(2441, 9000), F(6059, 9000))
    eq("r9.contract.ideal_q", contract["ideal_q"], LIPSCHITZ*norm)
    eq("r9.contract.root_box", contract["root_drive_interval"], bracket)
    eq("r9.contract.margin", contract["coupling_drive_margin"], norm*radius)
    protected = ((F(0), F(1, 200), F(1, 200)), (F(0), F(-1, 400), F(-1, 400)))
    checks = {"positive_drift_margin": 0 < M < LO < HI,
        "positive_rate_box": 0 < RATE_BOX[0] < TARGET < RATE_BOX[1] < 1/H,
        "ideal_coupling_contraction": LIPSCHITZ*norm < 1,
        "root_bracket_inside_box": LO < bracket[0] < bracket[1] < HI,
        "all_bracket_targets_preserve_box": LO < bracket[0]-norm*radius and bracket[1]+norm*radius < HI,
        "protected_linear_example": tuple(x[1]+x[2] for x in protected) == (F(1, 100), F(-1, 200)),
        "protected_example_norm": sum(v*v for row in protected for v in row) == F(1, 16000)}
    check("r9.contract.all_exact_checks", checks == contract["checks"] and all(checks.values()))
    check("r9.protected_example_not_execution", contract["protected_example_is_algebra_only"] is True)
    check("r9.r8_sources", data["r8_core_sha256"] == CORE_SHA and data["r8_qualifier_sha256"] == QUALIFIER_SHA)
    for item in data["formats"]:
        kind, label = item["format"], "r9." + item["format"]
        ref = bound[kind]
        drive = -ref["c"]
        gate = F(1, 10**8 if kind == "F64" else 10**5)
        eq(label + ".fixed_gate", item["gate"], gate)
        check(label + ".actual_r8_scalar", item["input_scalar_sha256"] == ref["sha"])
        eq(label + ".reference_drive", item["reference_drive"], drive)
        eq(label + ".reference_rate", item["reference_ideal_rate_interval"], ref["rate"])
        eq(label + ".reference_error", item["reference_local_target_error"], ref["error"])
        ideal = tuple(drive-sum(w)*TARGET for w in INTENDED_W) + sum(INTENDED_W, ())
        expected = compiled_bytes(ideal, kind, label)
        fields, raw = saved_field(label, item, entries, expected, kind)
        weights, rows = (fields[2:4], fields[4:6]), item["rows"]
        check(label + ".two_rows", len(rows) == 2)
        row_bounds, residuals, qs = [], [], []
        for i, row in enumerate(rows):
            name = label + ".row" + str(i)
            check(name + ".index", row["index"] == i)
            eq(name + ".bias", row["bias"], fields[i])
            eq(name + ".weights", row["weights"], weights[i])
            corners = [(corner, fields[i]+sum(w*x for w, x in zip(weights[i], corner)))
                       for corner in product(RATE_BOX, repeat=2)]
            enclosure = (min(v for _, v in corners), max(v for _, v in corners))
            eq(name + ".four_vertices_drive_box", row["all_rate_box_drive_interval"], enclosure)
            check(name + ".preserves_box", LO <= enclosure[0] <= enclosure[1] <= HI and row["rate_box_preserved"] is True)
            target_drive = fields[i]+sum(weights[i])*TARGET
            eq(name + ".target_drive", row["target_drive"], target_drive)
            check(name + ".target_in_box", LO <= target_drive <= HI and row["target_drive_in_box"] is True)
            drive_error = abs(target_drive-drive)
            eq(name + ".drive_error", row["target_drive_error"], drive_error)
            q = LIPSCHITZ*sum(map(abs, weights[i]))
            epsilon = ref["error"]+LIPSCHITZ*drive_error
            eq(name + ".actual_weight_row_gain", row["lipschitz_row_sum"], q)
            eq(name + ".target_residual", row["target_residual_upper"], epsilon)
            qs.append(q); residuals.append(epsilon)
            row_bounds.append({"row": i, "vertices": corners, "drive_interval": enclosure})
        q, epsilon = max(qs), max(residuals)
        check(label + ".strict_contraction", 0 <= q < 1)
        error = epsilon/(1-q)
        eq(label + ".q", item["contraction_q"], q)
        eq(label + ".epsilon", item["target_residual_upper"], epsilon)
        eq(label + ".epsilon_over_one_minus_q", item["true_unique_fixed_point_component_error_upper"], error)
        interval = (max(RATE_BOX[0], TARGET-error), min(RATE_BOX[1], TARGET+error))
        eq(label + ".fixed_point_intervals", item["true_unique_fixed_point_rate_intervals"], (interval, interval))
        check(label + ".frozen_gate_pass", error <= gate and item["accepted"] is True and item["status"] == "accepted")
        check(label + ".no_new_rate_or_forward_calls", item["new_rate_evaluations"] == item["new_network_forward_iterations"] == 0)
        result["r9_formats"].append({"format": kind, "field_sha256": sha(raw), "q": q,
            "target_residual": epsilon, "component_error_bound": error, "gate": gate,
            "display_q": float(q), "display_error_bound": float(error), "vertices": row_bounds})


def r10_check(data, entries, bound, raw, result):
    helper = sha(raw[R9 + "/compile_fields.py"])
    check("r10.helper_source_before_after", data["helper_sha256"] == data["helper_sha256_after"] == helper)
    check("r10.helper_main_not_executed", data["helper_main_executed"] is False)
    eq("r10.frozen_clock_box", data["clock_box"], (F(1), F(3, 2)))
    eq("r10.fixed_physical_h", data["fixed_physical_h"], H)
    eq("r10.target_rate", data["target_rate"], F(2, 5))
    eq("r10.target_mean_identity", data["target_mean"], 1/F(2, 5)-H)
    for item in data["formats"]:
        kind, label = item["format"], "r10." + item["format"]
        ref = bound[kind]
        gate = F(1, 10**9 if kind == "F64" else 10**7)
        eq(label + ".fixed_gate", item["gate"], gate)
        check(label + ".actual_r8_scalar", item["original_scalar_sha256"] == ref["sha"])
        eq(label + ".original_drift", item["original_drift"], ref["c"])
        eq(label + ".original_mean", item["original_ideal_mean_interval"], ref["mean"])
        eq(label + ".original_rate", item["original_ideal_rate_interval"], ref["rate"])
        eq(label + ".original_error", item["original_target_error"], ref["error"])
        proposal = (1/F(2, 5)-H)*2/sum(ref["mean"])
        eq(label + ".single_mean_clock_proposal", item["real_clock_proposal"], proposal)
        expected = ref["raw"] + compiled_bytes((proposal,), kind, label)
        fields, field_raw = saved_field(label, item, entries, expected, kind)
        check(label + ".preserved_actual_c_bytes", field_raw[:len(ref["raw"])] == ref["raw"])
        eq(label + ".preserved_c", fields[0], ref["c"])
        clock = fields[1]
        check(label + ".positive_frozen_clock_box", F(1) <= clock <= F(3, 2))
        physical_mean = tuple(clock*x for x in ref["mean"])
        denominator = tuple(H+x for x in physical_mean)
        check(label + ".positive_ordered_denominator", 0 < denominator[0] <= denominator[1])
        rate = (1/denominator[1], 1/denominator[0])
        error = max(abs(x-F(2, 5)) for x in rate)
        for suffix, actual, expected_value in (
            ("mean_times_actual_clock", item["physical_mean_interval"], physical_mean),
            ("fixed_h_denominator", item["denominator_interval"], denominator),
            ("inverse_rate_interval", item["ideal_physical_rate_interval"], rate),
            ("actual_target_error", item["ideal_target_error_upper"], error),
            ("physical_h_unchanged", item["physical_h"], H),
            ("target_rate", item["target_rate"], F(2, 5)),
            ("tail_drift", item["tail_physical_drift"], ref["c"]/clock),
            ("physical_diffusion", item["physical_diffusion_D"], F(8, 25)/clock),
            ("clock_conversion_error", item["clock_conversion_error"], abs(clock-proposal))):
            eq(label + "." + suffix, actual, expected_value)
        check(label + ".frozen_gate_pass", error <= gate and item["accepted"] is True and item["status"] == "accepted")
        result["r10_formats"].append({"format": kind, "field_sha256": sha(field_raw), "c": fields[0],
            "clock": clock, "physical_h": H, "physical_rate_interval": rate,
            "target_error_bound": error, "gate": gate, "display_clock": float(clock),
            "display_error_bound": float(error)})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root", type=Path, default=Path(__file__).resolve().parent)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    output = args.output or args.source_root/"R9_R10_SAVED_RESULT_RECHECK.json"
    if output.exists():
        raise SystemExit("Refuse to replace an existing audit result")
    began = time.perf_counter()
    result = {"schema": "hepta.audit.r9-r10-saved-result.v1", "accepted": False,
        "cutoff_commit": CUTOFF, "execution_source_commit": EXEC_SOURCE,
        "utc": datetime.now(timezone.utc).isoformat(), "checker_sha256": sha(Path(__file__).read_bytes()),
        "upstream_imports": False, "scientific_executions": 0, "provider_executions": 0,
        "r9_formats": [], "r10_formats": [], "original_execution_records": [],
        "scope": {"original_binary_files_opened": False, "field_hex_and_receipt_hashes_recomputed": True,
            "analytic_lipschitz_theorem_reproved": False, "ode_solver_rerun": False,
            "original_configuration_files_opened": False, "runtime_adoption": False}}
    try:
        raw = load_inputs(args.source_root, result)
        bound = bind_r8(json.loads(raw["R8_RESULTS.json"]))
        r9, m9 = common_run(R9, "compile_fields.py", raw, result)
        r10, m10 = common_run(R10, "compile_clock.py", raw, result)
        r9_check(r9, m9, bound, result)
        r10_check(r10, m10, bound, raw, result)
        # Inspect syntax only: never execute this runner or an upstream module.
        tree = ast.parse(raw["run_saved.py"])
        getrusage = [n for n in ast.walk(tree) if isinstance(n, ast.Call)
                     and isinstance(n.func, ast.Attribute) and n.func.attr == "getrusage"]
        check("runner.one_process_cumulative_rusage_sample", len(getrusage) == 1
              and isinstance(getrusage[0].args[0], ast.Attribute)
              and getrusage[0].args[0].attr == "RUSAGE_SELF")
        source = raw["run_saved.py"].decode()
        check("runner.timer_after_config_and_directory", source.index("config=json.loads")
              < source.index("container.mkdir") < source.index("before=time.perf_counter()"))
        check("runner.timer_before_manifest_and_receipt_write", source.index('receipt["elapsed_seconds"]')
              < source.index('receipt["files"]=[]') < source.index('(container/"EXECUTION_RECEIPT.json").write_text'))
        for path, data in raw.items():
            check(path + ".unchanged_after_audit", (args.source_root/path).read_bytes() == data)
        result["accepted"] = True
    except Exception as error:
        result["failure"] = {"type": type(error).__name__, "message": str(error)}
    result["timing_interpretation"] = {
        "wrapper_window": "After imports/config/directory creation; before final manifest/receipt serialization.",
        "compiler_window": "Saved compiler-specific partial window before final serialization.",
        "rusage": "RUSAGE_SELF is process cumulative, not a difference over the wrapper timer.",
        "not_claimed": ["complete end-to-end latency", "new ODE solve cost", "coupled trajectory cost", "runtime throughput"]}
    result["checks"] = CHECKS
    result["check_count"] = len(CHECKS)
    result["elapsed_seconds_before_result_write"] = time.perf_counter()-began
    result["python"] = sys.version
    output.write_text(json.dumps(wire(result), ensure_ascii=False, indent=2, allow_nan=False)+"\n")
    print(json.dumps({"accepted": result["accepted"], "check_count": len(CHECKS),
        "failure": result.get("failure"), "result_bytes": output.stat().st_size,
        "result_sha256": sha(output.read_bytes()),
        "elapsed_seconds_before_result_write": result["elapsed_seconds_before_result_write"]}, indent=2))
    return 0 if result["accepted"] else 1


if __name__ == "__main__":
    raise SystemExit(main())

