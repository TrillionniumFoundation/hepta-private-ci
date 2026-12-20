"""Exact reception from ROOT-frozen raw-result bindings. No Core, oracle or H imports."""
import argparse
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import resource
import signal
import time

Q = 65536
FUNCTION = "ndu_q16_exact"
MENU_SHA256 = "059f3c17613389706b94e5a969f62b21b47036023e9436c31e994bd1a148b0b2"
CORE_SHA256 = "bb265d3b7e4cf70a552f527059ca84949a60627ed2a061552052f2dfe4b59a0c"
CASE_IDS = [
    "Z_all_zero", "O_left_deterministic_one", "O_right_deterministic_one",
    "V_max_variance", "V_max_variance_swapped", "R_rare_unit", "R_rare_tiny",
    "E_equal_payoffs_exact_root", "D_both_remainders",
    "D_both_remainders_swapped", "M_moderate_exact_C", "Z_unused_high_payoff",
    "MONO_a1024", "MONO_a1025",
]
GUARDS = [
    ("GUARD_p_65537", [65537, 0, 0]),
    ("GUARD_a_uint32_max", [0, 4294967295, 0]),
    ("GUARD_b_65537", [65536, 0, 65537]),
]
FILE_CAP = 1048576
TOTAL_CAP = 2097152
POLYNOMIAL_CALLS = 0


def require(condition, message):
    if not condition:
        raise ValueError(message)


def rational(value):
    return str(value.numerator) + "/" + str(value.denominator)


def pointer(document, address):
    """Resolve a frozen RFC6901 field path; do not guess any HIA response API."""
    require(type(address) is str and (address == "" or address.startswith("/")), "bad JSON pointer")
    current = document
    if address == "":
        return current
    for raw in address[1:].split("/"):
        index = 0
        while index < len(raw):
            if raw[index] == "~":
                require(index + 1 < len(raw) and raw[index + 1] in "01", "bad JSON pointer escape")
                index += 2
            else:
                index += 1
        token = raw.replace("~1", "/").replace("~0", "~")
        if type(current) is dict:
            require(token in current, "JSON pointer key absent")
            current = current[token]
        elif type(current) is list:
            require(token == "0" or (token and token[0] in "123456789" and token.isascii() and token.isdigit()), "bad JSON array index")
            index = int(token)
            require(index < len(current), "JSON array index outside raw result")
            current = current[index]
        else:
            raise ValueError("JSON pointer crosses scalar")
    return current


def check_sha(value):
    require(type(value) is str and len(value) == 64 and all(c in "0123456789abcdef" for c in value), "bad frozen SHA256")


class OriginalReader:
    def __init__(self):
        self.raw_by_path = {}
        self.record_by_path = {}

    def load(self, descriptor):
        require(type(descriptor) is dict, "original descriptor")
        check_sha(descriptor["sha256"])
        path = Path(descriptor["path"])
        require(path.is_absolute(), "original path must be absolute")
        key = str(path.resolve())
        raw = path.read_bytes()
        require(len(raw) <= FILE_CAP, "original exceeds one-MiB cap")
        require(hashlib.sha256(raw).hexdigest() == descriptor["sha256"], "original SHA mismatch")
        if key in self.raw_by_path:
            require(raw == self.raw_by_path[key], "original changed between reads")
        self.raw_by_path[key] = raw
        self.record_by_path[key] = {"path": key, "bytes": len(raw), "sha256": descriptor["sha256"]}
        return json.loads(raw)

    def postimage(self):
        for path, raw in self.raw_by_path.items():
            require(Path(path).read_bytes() == raw, "original changed before reception end")


def polynomial(value):
    global POLYNOMIAL_CALLS
    POLYNOMIAL_CALLS += 1
    return value * Fraction(9, 8) + value ** 3 * Fraction(1, 32)


def reconstruct_ce(p, a, b):
    """Pairwise two-point variance, independent of oracle's centered-moment loop."""
    probability = Fraction(p, Q)
    left, right = Fraction(a, Q), Fraction(b, Q)
    mean = probability * left + (1 - probability) * right
    variance = probability * (1 - probability) * (left - right) ** 2
    return mean - variance / 4


def check_workload_shape(workload, count):
    require(type(workload) is dict and set(workload) == {"schema", "cases", "warmup_iterations", "repetitions"}, "workload exact top-level shape")
    require(workload["schema"] == "hepta.hia.agent.workload.v1", "live workload schema")
    require(type(workload["warmup_iterations"]) is int and workload["warmup_iterations"] == 0, "no extra warmups")
    require(type(workload["repetitions"]) is int and workload["repetitions"] == 1, "single frozen repetition")
    require(type(workload["cases"]) is list and len(workload["cases"]) == count, "workload case count")
    for case in workload["cases"]:
        require(type(case) is dict and set(case) == {"function", "arguments", "expected"}, "workload case exact shape")
        require(case["function"] == FUNCTION, "wrong entry function")


def check_authority_records(bindings, reader):
    """ROOT freezes these exact raw receipt fields after observing the real run."""
    records = bindings["authority_records"]
    require(type(records) is list and len(records) >= 1, "normal native receipt bindings required")
    checked = []
    for record in records:
        raw = reader.load(record["original"])
        require(type(record["equalities"]) is list and len(record["equalities"]) >= 1, "authority fields absent")
        for equality in record["equalities"]:
            observed = pointer(raw, equality["pointer"])
            require(type(observed) is type(equality["expected"]) and observed == equality["expected"], "frozen native receipt field differs")
            checked.append({"original_sha256": record["original"]["sha256"], "pointer": equality["pointer"], "expected": equality["expected"]})
    return checked


def receive_valid(bindings, menu, workload, reader, seen):
    require([case["id"] for case in menu["cases"]] == CASE_IDS, "original 14-case order")
    observations = bindings["valid_cases"]
    require(type(observations) is list and [item["id"] for item in observations] == CASE_IDS, "full ordered valid observation family")
    check_workload_shape(workload, 14)
    records, results = [], {}
    for index, (case, item, request) in enumerate(zip(menu["cases"], observations, workload["cases"])):
        arguments = [case["p"], case["a"], case["b"]]
        require(all(type(value) is int and 0 <= value <= Q for value in arguments), "original valid input domain")
        require(request["arguments"] == arguments and all(type(v) is int for v in request["arguments"]), "native workload arguments differ")
        expected = request["expected"]
        require(type(expected) is dict and set(expected) == {"status", "values"} and expected["status"] == "returned", "expected return shape")
        require(type(expected["values"]) is list and len(expected["values"]) == 1 and type(expected["values"][0]) is int, "one expected integer")
        raw = reader.load(item["original"])
        location = (str(Path(item["original"]["path"]).resolve()), item["values_pointer"])
        require(location not in seen, "same raw observation reused for two cases")
        seen.add(location)
        require(pointer(raw, item["status_pointer"]) == "returned", "native valid input did not return")
        values = pointer(raw, item["values_pointer"])
        require(type(values) is list and len(values) == 1 and type(values[0]) is int, "native ABI must yield one JSON integer")
        k = values[0]
        require(0 <= k < Q, "native result grid range")
        ce = reconstruct_ce(*arguments)
        lower, upper = polynomial(Fraction(k, Q)), polynomial(Fraction(k + 1, Q))
        require(lower <= ce < upper, "native result is not exact floor(Q*U)")
        require(k == expected["values"][0], "native result differs from independent expected workload")
        if "expected_k" in case:
            require(k == case["expected_k"], "analytic integer fixture")
        if "exact_C" in case:
            require(ce == Fraction(case["exact_C"]), "analytic CE fixture")
        if "exact_U" in case:
            require(polynomial(Fraction(case["exact_U"])) == ce and Fraction(k, Q) == Fraction(case["exact_U"]), "exact-root equality fixture")
        if case.get("true_U_strictly_positive", False):
            require(ce > 0 and k == 0, "rare positive utility lower zero fixture")
        records.append({
            "id": case["id"], "workload_index": index, "arguments": arguments, "native_k": k,
            "ce": rational(ce), "F_lower": rational(lower), "F_upper": rational(upper),
            "lower_margin": rational(ce - lower), "strict_upper_margin": rational(upper - ce),
            "raw_result_sha256": item["original"]["sha256"],
            "status_pointer": item["status_pointer"], "values_pointer": item["values_pointer"],
        })
        results[case["id"]] = (ce, k)
    for left, right in [
        ("O_left_deterministic_one", "O_right_deterministic_one"),
        ("V_max_variance", "V_max_variance_swapped"),
        ("D_both_remainders", "D_both_remainders_swapped"),
    ]:
        require(results[left] == results[right], "native law-exchange symmetry")
    require(results["MONO_a1024"][0] < results["MONO_a1025"][0], "true CE increase")
    require(results["MONO_a1024"][1] == results["MONO_a1025"][1] == 454, "monotonicity repair regression")
    return records


def receive_guards(bindings, reader, seen):
    group = bindings["guard_group"]
    if group is None:
        return {"status": "NOT_OBSERVED", "case_count": 0, "cases": []}
    workload = reader.load(group["workload_original"])
    check_workload_shape(workload, 3)
    require([item["id"] for item in group["cases"]] == [item[0] for item in GUARDS], "guard observation order")
    results = []
    for (identifier, arguments), item, request in zip(GUARDS, group["cases"], workload["cases"]):
        require(request["arguments"] == arguments and all(type(v) is int for v in request["arguments"]), "guard workload arguments")
        require(request["expected"] == {"status": "trapped"}, "guard expected shape")
        raw = reader.load(item["original"])
        location = (str(Path(item["original"]["path"]).resolve()), item["status_pointer"])
        require(location not in seen, "same trap observation reused")
        seen.add(location)
        require(pointer(raw, item["status_pointer"]) == "trapped", "u32 out-of-domain call did not trap")
        results.append({"id": identifier, "arguments": arguments, "observed_status": "trapped", "raw_result_sha256": item["original"]["sha256"], "status_pointer": item["status_pointer"], "native_trap_code_not_inferred_from_abort": True})
    return {"status": "COMPLETE_FIXED_THREE_TRAP_OBSERVATIONS", "case_count": 3, "cases": results}


def encode(value):
    return (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode("utf-8")


def write_output(out, name, value, outputs):
    data = encode(value)
    require(len(data) <= FILE_CAP, "single output cap")
    require(sum(item["bytes"] for item in outputs) + len(data) <= TOTAL_CAP, "total output cap")
    with (out / name).open("xb") as stream:
        stream.write(data)
    outputs.append({"name": name, "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()})


def timeout_handler(signum, frame):
    raise TimeoutError("fixed 20-second wall budget")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--bindings", required=True)
    parser.add_argument("--bindings-sha256", required=True)
    parser.add_argument("--out-dir", required=True)
    args = parser.parse_args()
    check_sha(args.bindings_sha256)
    resource.setrlimit(resource.RLIMIT_CPU, (10, 12))
    resource.setrlimit(resource.RLIMIT_AS, (134217728, 134217728))
    signal.signal(signal.SIGALRM, timeout_handler)
    signal.alarm(20)
    start_wall, start_cpu = time.monotonic_ns(), time.process_time_ns()
    out = Path(args.out_dir)
    out.mkdir(parents=True, exist_ok=False)
    outputs, reader = [], OriginalReader()
    try:
        bindings = reader.load({"path": str(Path(args.bindings).resolve()), "sha256": args.bindings_sha256})
        require(bindings["schema"] == "hia_q16_native_reception_bindings_v1", "frozen bindings schema")
        require(bindings["state"] == "FROZEN_ACTUAL_ROOT_BINDINGS", "template or unfrozen native bindings")
        require(bindings["core_original"]["sha256"] == CORE_SHA256, "Core file pin")
        require(bindings["menu_original"]["sha256"] == MENU_SHA256, "original menu pin")
        reader.load(bindings["core_original"])
        menu = reader.load(bindings["menu_original"])
        workload = reader.load(bindings["workload_original"])
        require(menu["schema"] == "hia_q16_exact_compare_static_review_v1_fixed_menu" and menu["case_count"] == 14 and menu["Q"] == Q, "original menu metadata")
        authority = check_authority_records(bindings, reader)
        write_output(out, "ADMISSION.json", {
            "schema": "hia_q16_exact_reception_admission_v1",
            "bindings_sha256": args.bindings_sha256, "core_file_sha256": CORE_SHA256,
            "menu_sha256": MENU_SHA256, "authority_field_checks": authority,
            "authority_pointer_meanings_frozen_and_reviewed_by_ROOT": True,
            "no_HIA_API_inferred_or_called": True,
        }, outputs)
        seen = set()
        valid = receive_valid(bindings, menu, workload, reader, seen)
        guards = receive_guards(bindings, reader, seen)
        require(POLYNOMIAL_CALLS == 29, "fixed reception polynomial evaluations")
        reader.postimage()
        write_output(out, "EXACT_CASE_RECEPTION.json", {"schema": "hia_q16_exact_native_case_reception_v1", "valid_cases": valid, "guard_group": guards}, outputs)
        status = "COMPLETE_FIXED_14_EXACT_NATIVE_VALUE_RECEPTION"
        if guards["case_count"] == 3:
            status = "COMPLETE_FIXED_14_EXACT_VALUES_AND_THREE_TRAP_OBSERVATIONS"
        write_output(out, "RESULT.json", {
            "schema": "hia_q16_exact_reception_result_v1", "status": status,
            "valid_cases": 14, "exact_polynomial_endpoint_evaluations": 28,
            "extra_exact_root_identity_evaluations": 1, "rational_polynomial_evaluations": POLYNOMIAL_CALLS,
            "guard_observations": guards["case_count"], "new_inverse_searches": 0,
            "oracle_or_core_imports": 0, "H_or_native_calls": 0,
            "cpu_nanoseconds": time.process_time_ns() - start_cpu,
            "wall_nanoseconds": time.monotonic_ns() - start_wall,
            "source_provenance_scope": "Checks ROOT-frozen original bytes and field equalities; ROOT must separately authenticate native request/artifact/runtime origin.",
            "whole_domain_native_lowering_refinement": False,
            "original_model_bounds_or_thresholds_changed": False,
        }, outputs)
        write_output(out, "READBACK.json", {"schema": "hia_q16_exact_reception_readback_v1", "originals": list(reader.record_by_path.values()), "postimages_equal": True}, outputs)
        manifest = {"schema": "hia_q16_exact_reception_manifest_v1", "payloads": list(outputs), "payload_count": len(outputs), "payload_bytes": sum(item["bytes"] for item in outputs)}
        write_output(out, "MANIFEST.json", manifest, outputs)
        signal.alarm(0)
        print(json.dumps({"status": status, "outputs": outputs}))
    except Exception as exc:
        failure = {"schema": "hia_q16_exact_reception_failure_v1", "status": "INCOMPLETE_RECEPTION", "exception_type": type(exc).__name__, "message": str(exc), "completed_outputs": outputs}
        if not (out / "FAILURE.json").exists():
            write_output(out, "FAILURE.json", failure, outputs)
        raise


if __name__ == "__main__":
    main()
