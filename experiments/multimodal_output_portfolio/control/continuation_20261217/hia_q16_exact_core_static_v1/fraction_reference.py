"""Independent Fraction reference for the frozen 14 valid inputs. ROOT execution only."""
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
FILE_CAP = 1048576
TOTAL_CAP = 2097152
POLYNOMIAL_CALLS = 0


def require(condition, message):
    if not condition:
        raise ValueError(message)


def rational(value):
    return str(value.numerator) + "/" + str(value.denominator)


def file_record(path):
    data = path.read_bytes()
    require(len(data) <= FILE_CAP, "input exceeds fixed single-file cap")
    return data, {"path": str(path.resolve()), "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def polynomial(value):
    global POLYNOMIAL_CALLS
    POLYNOMIAL_CALLS += 1
    return Fraction(9, 8) * value + value * value * value / 32


def centered_law(p, a, b):
    weights = [Fraction(p, Q), Fraction(Q - p, Q)]
    values = [Fraction(a, Q), Fraction(b, Q)]
    mean = sum((weight * value for weight, value in zip(weights, values)), Fraction(0))
    variance = sum((weight * (value - mean) ** 2 for weight, value in zip(weights, values)), Fraction(0))
    ce = mean - variance / 4
    require(0 <= ce <= 1, "reference CE domain")
    return mean, variance, ce


def exact_floor(ce, counters):
    """Independent rational bisection; no Core quotient/remainder or execution."""
    lower, upper = 0, Q
    require(polynomial(Fraction(lower, Q)) <= ce < polynomial(Fraction(upper, Q)), "initial bracket")
    for _ in range(16):
        middle = (lower + upper) // 2
        if polynomial(Fraction(middle, Q)) <= ce:
            lower = middle
        else:
            upper = middle
        counters["rational_bisection_comparisons"] += 1
    require(upper == lower + 1, "fixed bisection did not close to one grid step")
    require(polynomial(Fraction(lower, Q)) <= ce < polynomial(Fraction(upper, Q)), "final bracket")
    return lower


def build_reference(menu, counters):
    require(menu["schema"] == "hia_q16_exact_compare_static_review_v1_fixed_menu", "menu schema")
    require(menu["Q"] == Q and menu["case_count"] == 14, "fixed Q or case count")
    require([case["id"] for case in menu["cases"]] == CASE_IDS, "fixed case order")
    workload, certificates = [], []
    results = {}
    for case in menu["cases"]:
        args = [case["p"], case["a"], case["b"]]
        require(all(type(value) is int and 0 <= value <= Q for value in args), "valid input domain")
        mean, variance, ce = centered_law(*args)
        k = exact_floor(ce, counters)
        if "expected_k" in case:
            require(k == case["expected_k"], "analytic expected-k fixture")
        if "exact_C" in case:
            require(ce == Fraction(case["exact_C"]), "analytic CE fixture")
        if "exact_U" in case:
            exact_u = Fraction(case["exact_U"])
            require(polynomial(exact_u) == ce and k == Q * exact_u, "exact-root equality fixture")
        if case.get("true_U_strictly_positive", False):
            require(ce > 0 and k == 0, "positive true U but zero encoded lower")
        if "C_times_Q" in case:
            require(Q * ce == Fraction(case["C_times_Q"]), "QC analytic fixture")
        if "C_times_Q_integer_part" in case:
            require(Q * ce == case["C_times_Q_integer_part"] + Fraction(case["C_times_Q_fractional_part"]), "QC fractional fixture")
        lower_value = polynomial(Fraction(k, Q))
        upper_value = polynomial(Fraction(k + 1, Q))
        workload.append({"function": FUNCTION, "arguments": args, "expected": {"status": "returned", "values": [k]}})
        certificates.append({
            "id": case["id"], "args": args,
            "mean": rational(mean), "variance_centered": rational(variance), "ce": rational(ce),
            "k": k, "F_k_over_Q": rational(lower_value), "F_k_plus_one_over_Q": rational(upper_value),
            "lower_margin": rational(ce - lower_value),
            "strict_upper_margin": rational(upper_value - ce),
            "rational_bisection_comparisons": 16,
            "observed_native_result": False,
        })
        results[case["id"]] = (ce, k)
        counters["valid_cases"] += 1
    for left, right in [
        ("O_left_deterministic_one", "O_right_deterministic_one"),
        ("V_max_variance", "V_max_variance_swapped"),
        ("D_both_remainders", "D_both_remainders_swapped"),
    ]:
        require(results[left] == results[right], "law-exchange symmetry")
    require(results["MONO_a1024"][0] < results["MONO_a1025"][0], "true CE increase")
    require(results["MONO_a1024"][1] == results["MONO_a1025"][1] == 454, "repaired monotonicity pair")
    require(counters == {"valid_cases": 14, "rational_bisection_comparisons": 224}, "fixed reference menu")
    return workload, certificates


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
    parser.add_argument("--menu", required=True)
    parser.add_argument("--core", required=True)
    parser.add_argument("--out-dir", required=True)
    args = parser.parse_args()
    require(CORE_SHA256 != "__CORE_SHA256_PENDING__", "Core identity not frozen")
    resource.setrlimit(resource.RLIMIT_CPU, (10, 12))
    resource.setrlimit(resource.RLIMIT_AS, (134217728, 134217728))
    signal.signal(signal.SIGALRM, timeout_handler)
    signal.alarm(20)
    start_wall, start_cpu = time.monotonic_ns(), time.process_time_ns()
    out = Path(args.out_dir)
    out.mkdir(parents=True, exist_ok=False)
    outputs, counters = [], {"valid_cases": 0, "rational_bisection_comparisons": 0}
    try:
        menu_bytes, menu_record = file_record(Path(args.menu))
        core_bytes, core_record = file_record(Path(args.core))
        source_bytes, source_record = file_record(Path(__file__))
        require(menu_record["sha256"] == MENU_SHA256, "frozen menu SHA mismatch")
        require(core_record["sha256"] == CORE_SHA256, "frozen Core SHA mismatch")
        menu = json.loads(menu_bytes)
        admission = {
            "schema": "hia_q16_fraction_reference_admission_v1",
            "inputs": {"menu": menu_record, "core": core_record, "source": source_record},
            "input_core_is_hashed_only_not_interpreted": True,
            "resource_limits": {"cpu_soft_seconds": 10, "cpu_hard_seconds": 12, "wall_alarm_seconds": 20, "address_space_bytes": 134217728},
        }
        write_output(out, "ADMISSION.json", admission, outputs)
        workload, certificates = build_reference(menu, counters)
        require(POLYNOMIAL_CALLS == 309, "fixed total rational polynomial evaluations")
        require(Path(args.menu).read_bytes() == menu_bytes, "menu changed during reference")
        require(Path(args.core).read_bytes() == core_bytes, "Core changed during reference")
        require(Path(__file__).read_bytes() == source_bytes, "source changed during reference")
        write_output(out, "EXPECTED_WORKLOAD.json", {
            "schema": "hepta.hia.agent.workload.v1",
            "cases": workload, "warmup_iterations": 0, "repetitions": 1,
        }, outputs)
        write_output(out, "ORACLE_CERTIFICATES.json", {
            "schema": "hia_q16_centered_variance_fraction_certificates_v1",
            "cases": certificates, "counters": counters,
            "method": "centered variance and exact Fraction polynomial bisection",
            "no_core_quotient_remainder_or_native_interpretation": True,
        }, outputs)
        result = {
            "schema": "hia_q16_fraction_reference_result_v1",
            "status": "COMPLETE_FIXED_14_FRACTION_REFERENCE",
            "counters": counters, "rational_polynomial_evaluations": POLYNOMIAL_CALLS,
            "native_or_H_calls": 0,
            "cpu_nanoseconds": time.process_time_ns() - start_cpu,
            "wall_nanoseconds": time.monotonic_ns() - start_wall,
            "model_bounds_or_threshold_changes": False,
        }
        write_output(out, "RESULT.json", result, outputs)
        manifest = {"schema": "hia_q16_fraction_reference_manifest_v1", "payloads": list(outputs), "payload_count": len(outputs), "payload_bytes": sum(item["bytes"] for item in outputs)}
        write_output(out, "MANIFEST.json", manifest, outputs)
        signal.alarm(0)
        print(json.dumps({"status": result["status"], "outputs": outputs}))
    except Exception as exc:
        failure = {"schema": "hia_q16_fraction_reference_failure_v1", "status": "INCOMPLETE_REFERENCE", "exception_type": type(exc).__name__, "message": str(exc), "counters": counters, "completed_outputs": outputs}
        if not (out / "FAILURE.json").exists():
            write_output(out, "FAILURE.json", failure, outputs)
        raise


if __name__ == "__main__":
    main()
