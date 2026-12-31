"""Finite exact-rational qualification; no model, native kernel, or solver."""
import hashlib
import json
import os
import platform
import resource
import stat
import sys
import time
import types
from fractions import Fraction as F
from pathlib import Path

def require(ok, message):
    if not ok:
        raise AssertionError(message)

def pin(data):
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}

def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()

def read_regular(path, cap):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    with os.fdopen(fd, "rb") as stream:
        before = os.fstat(stream.fileno())
        require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
                and before.st_uid == os.getuid(), "owned single-link regular source")
        require(before.st_size <= cap, "input byte cap")
        raw = stream.read(cap + 1)
        after = os.fstat(stream.fileno())
    require((before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns)
            == (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns),
            "input changed during bounded read")
    require(len(raw) == before.st_size and len(raw) <= cap, "complete bounded read")
    return raw

def write_once(path, value):
    raw = canonical(value)
    require(len(raw) <= 1 << 20, "artifact byte cap")
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "wb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    return pin(raw)

def load_core(raw, path):
    name = "pft_exact_layernorm_geometry"
    module = types.ModuleType(name)
    module.__file__ = str(path)
    sys.modules[name] = module
    exec(compile(raw, str(path), "exec"), module.__dict__)
    return module

SMALL_WORDS = {
    0: 0x00000000, 1: 0x3f800000, -1: 0xbf800000,
    2: 0x40000000, -2: 0xc0000000, 3: 0x40400000,
    -3: 0xc0400000, 4: 0x40800000, 5: 0x40a00000,
    6: 0x40c00000, 7: 0x40e00000, 8: 0x41000000,
}

def words(values):
    return b"".join(value.to_bytes(4, "little") for value in values)

def small(values):
    return words([SMALL_WORDS[value] for value in values])

def base(d=2, k=1, bits=64):
    return dict(d=d, k=k, gamma=small([1] * d), beta=small([0] * d),
                parent_rows=small([0] * (d * k)),
                candidate_rows=small([0] * (d * k)),
                edited_row_ids=tuple(101 + i for i in range(k)),
                outside_row_id=999, temperature=F(1), fractional_bits=bits)

def exact(record):
    require(set(record) == {"numerator", "denominator"}, "exact fraction shape")
    return F(int(record["numerator"]), int(record["denominator"]))

def interval(record):
    bits = record["fractional_bits"]
    require(type(bits) is int and 0 <= bits <= 128, "dyadic precision")
    den = int(record["denominator"])
    require(den == 1 << bits, "declared dyadic grid")
    lo = F(int(record["lower_numerator"]), den)
    hi = F(int(record["upper_numerator"]), den)
    require(0 <= lo <= hi, "nonnegative ordered enclosure")
    return lo, hi

def encloses(record, target):
    lo, hi = interval(record)
    require(lo <= target <= hi, "exact value is enclosed")

def exact_interval(record, target):
    lo, hi = interval(record)
    require(lo == hi == target, "exact dyadic value")

def encloses_sqrt(record, squared):
    lo, hi = interval(record)
    require(lo * lo <= squared <= hi * hi, "independent exact squared endpoint comparison")


def run_suite(api, event, counts, rows, outputs):
    def call(arguments):
        counts["geometry_attempts"] += 1
        try:
            result = api.verify_geometry(**arguments)
        except ValueError:
            counts["geometry_rejections_returned"] += 1
            raise
        counts["geometry_results_returned"] += 1
        outputs.append({"call": counts["geometry_attempts"], "result": result})
        counts["pair_records_returned"] += len(result["pairs"])
        counts["coordinate_pair_visits_returned"] += result["formula_work_counts"]["coordinate_pair_visits"]
        counts["isqrt_calls_returned"] += result["formula_work_counts"]["isqrt_calls"]
        require(result["schema"] == "pft.layernorm-head-f32-geometry.v1", "core schema")
        require(result["native_error_bound_proved"] is False, "no native error proof")
        require(result["outside_index"] == 0 and result["row_ids"][0] == arguments["outside_row_id"],
                "outside index and external row identity")
        for field in ("gamma", "beta", "parent_rows", "candidate_rows"):
            require(result["input_identity"][field]["sha256"] == pin(arguments[field])["sha256"]
                    and result["input_identity"][field]["bytes"] == len(arguments[field]),
                    "same immutable bytes bind the arithmetic")
        for field in ("feature_l2_error", "logit_oscillation_error"):
            item = result["optional_errors"][field]
            value = arguments.get(field)
            require(item["external_bound_verified_here"] is False, "no supplied-error proof")
            require(item["supplied"] is (value is not None), "None and explicit zero remain distinct")
            require(item["value"] is None if value is None else exact(item["value"]) == value,
                    "reported optional error matches the supplied assumption")
        return result

    def reject(arguments, expected_fragment):
        try:
            call(arguments)
        except ValueError as exc:
            require(expected_fragment in str(exc), "specific expected refusal")
            counts["expected_rejections_validated"] += 1
            return str(exc)
        raise AssertionError("invalid input was accepted")

    def case(name, category, function):
        counts["cases_attempted"] += 1
        event({"event": "STARTED", "case": name, "counts": dict(counts)})
        details = function()
        counts["cases_validated"] += 1
        counts[category] += 1
        row = {"case": name, "category": category, "status": "PASSED", "details": details}
        rows.append(row)
        event({"event": "VALIDATED", "case": name, "counts": dict(counts), "details": details})

    def protected_example(t):
        args = base(d=3)
        args.update(beta=small([1, 0, 0]), candidate_rows=small([0, -2, t]))
        r = call(args)
        w = (F(0), F(-2), F(t))
        require(w[0] == 0 and F(3, 2) * w[0] - w[1] / 2 == 1, "fixed protection and endpoint")
        expected_q = F(6 + 2 * (t + 1) ** 2)
        require(exact(r["pairs"][0]["a"]) == 0 and exact(r["pairs"][0]["q"]) == expected_q,
                "independent closed-form protected geometry")
        encloses_sqrt(r["maxima"]["ideal"]["radius"], expected_q)
        encloses(r["maxima"]["ideal"]["squared_radius"], expected_q)
        encloses(r["maxima"]["ideal"]["hoeffding_kl_bound_value"], expected_q / 8)
        return {"t": t, "protection": "0", "endpoint": "1", "expected_squared_radius": str(expected_q)}
    case("protected_t_zero", "positive_cases", lambda: protected_example(0))
    case("protected_t_minus_one", "positive_cases", lambda: protected_example(-1))

    def projection_order():
        args = base()
        args.update(gamma=small([1, 2]), candidate_rows=small([1, 1]))
        r = call(args)
        require(exact(r["pairs"][0]["q"]) == 1, "P Gamma, not Gamma P")
        exact_interval(r["maxima"]["ideal"]["radius"], F(1))
        return {"expected_q": "1", "incorrect_order_would_give": "0"}
    case("projection_gamma_order", "positive_cases", projection_order)

    def pair_maximum(second, target, pair):
        args = base(k=2)
        args.update(gamma=small([0, 0]), beta=small([1, 0]),
                    candidate_rows=small([2, 0, second, 0]))
        r = call(args)
        exact_interval(r["maxima"]["ideal"]["radius"], F(target))
        require(r["maxima"]["ideal"]["possibly_maximizing_pairs"] == [pair],
                "correct outside or edited-edited maximum")
        return {"expected_radius": target, "maximizing_pair": pair}
    case("outside_pair_maximum", "positive_cases", lambda: pair_maximum(3, 3, [2, 0]))
    case("edited_pair_maximum", "positive_cases", lambda: pair_maximum(-3, 5, [2, 1]))

    def error_envelope():
        args = base()
        args.update(gamma=small([0, 0]), beta=small([1, 0]),
                    candidate_rows=small([3, 4]), feature_l2_error=F(1, 2),
                    logit_oscillation_error=F(1, 4), temperature=F(2))
        r = call(args)
        exact_interval(r["maxima"]["ideal"]["radius"], F(3))
        exact_interval(r["maxima"]["with_feature_bound"]["radius"], F(11, 2))
        total = r["maxima"]["with_feature_and_logit_bounds"]
        exact_interval(total["radius"], F(23, 4))
        exact_interval(total["squared_radius"], F(529, 16))
        exact_interval(total["hoeffding_kl_bound_value"], F(529, 512))
        return {"ideal": "3", "feature_envelope": "11/2", "total_envelope": "23/4",
                "bound_value": "529/512", "native_error_proved": False}
    case("external_error_envelope", "positive_cases", error_envelope)

    def zero_error_not_proof():
        args = base()
        args.update(feature_l2_error=F(0), logit_oscillation_error=F(0))
        r = call(args)
        for item in r["optional_errors"].values():
            require(item["supplied"] is True and item["external_bound_verified_here"] is False,
                    "supplied zero is not an error proof")
        exact_interval(r["maxima"]["with_feature_and_logit_bounds"]["radius"], F(0))
        return {"explicit_zero_supplied": True, "native_error_proved": False}
    case("zero_error_not_native_proof", "positive_cases", zero_error_not_proof)

    def largest_f32():
        args = base()
        args.update(gamma=words([0x7f7fffff, 0]),
                    parent_rows=words([0xff7fffff, 0]),
                    candidate_rows=words([0x7f7fffff, 0]))
        r = call(args)
        maximum = ((1 << 24) - 1) << 104
        target = F(2 * maximum * maximum)
        require(exact(r["pairs"][0]["q"]) == target * target, "finite extreme exact q")
        exact_interval(r["maxima"]["ideal"]["radius"], target)
        return {"radius_integer_bits": target.numerator.bit_length(),
                "exact_parent_to_candidate_difference": "2 * max_finite_f32",
                "no_intermediate_float": True}
    case("largest_f32_exact_difference", "positive_cases", largest_f32)

    def smallest_f32():
        args = base(bits=128)
        args["candidate_rows"] = words([1, 0])
        r = call(args)
        target_squared = F(1, 1 << 298)
        require(exact(r["pairs"][0]["q"]) == target_squared, "positive subnormal q retained")
        lo, hi = interval(r["maxima"]["ideal"]["radius"])
        require(lo == 0 and hi == F(1, 1 << 128), "honest coarse absolute enclosure")
        require(lo * lo <= target_squared <= hi * hi, "subnormal squared enclosure")
        return {"q": "2^-298", "radius": "2^-149",
                "reported_lower": "0", "reported_upper": "2^-128", "q_is_not_zero": True}
    case("smallest_subnormal_precision_128", "positive_cases", smallest_f32)

    def exact_new_minus_old():
        args = base()
        args.update(parent_rows=words([1, 0]), candidate_rows=small([1, 0]))
        r = call(args)
        delta = F((1 << 149) - 1, 1 << 149)
        require(delta != 1 and exact(r["pairs"][0]["q"]) == delta * delta,
                "exact source subtraction cannot be replaced by rounded F32 delta")
        encloses_sqrt(r["maxima"]["ideal"]["radius"], delta * delta)
        return {"delta": "(2^149-1)/2^149", "different_from_rounded_one": True}
    case("new_minus_old_not_requantized", "positive_cases", exact_new_minus_old)

    def endian_and_zero():
        raw = words([0x3f800000, 0x0000803f, 0x00000000, 0x80000000])
        counts["standalone_decoder_attempts"] += 1
        decoded = api.decode_f32_le(raw, 4)
        counts["standalone_decoder_results_returned"] += 1
        require(decoded == (F(1), F(0x803f, 1 << 149), F(0), F(0)),
                "known little-endian words and signed zeros")
        return {"input_identity": pin(raw), "zero_encodings_distinct": True,
                "positive_and_negative_zero_equal_as_reals": True}
    case("little_endian_and_signed_zero", "positive_cases", endian_and_zero)

    def largest_shape():
        args = base(d=128, k=8)
        args["candidate_rows"] = small([value for row in range(1, 9)
                                       for value in [row] + [0] * 127])
        r = call(args)
        require(len(r["pairs"]) == 36, "all outside and edited pairs")
        require(r["formula_work_counts"]["coordinate_pair_visits"] == 4608,
                "declared maximum coordinate budget")
        require(exact(next(p for p in r["pairs"] if p["pair_indices"] == [8, 0])["q"]) == 8128,
                "independent maximum-shape q")
        encloses_sqrt(r["maxima"]["ideal"]["radius"], F(8128))
        require(r["maxima"]["ideal"]["possibly_maximizing_pairs"] == [[8, 0]],
                "complete cross-pair maximum")
        return {"d": 128, "k": 8, "pairs": 36, "coordinate_pair_visits": 4608, "maximum_q": "8128"}
    case("maximum_shape_one_case", "positive_cases", largest_shape)

    def zero_fractional_bits():
        args = base(d=3, bits=0)
        args["candidate_rows"] = small([0, -2, 0])
        r = call(args)
        require(interval(r["maxima"]["ideal"]["radius"]) == (F(2), F(3)), "precision-zero root")
        require(interval(r["maxima"]["ideal"]["squared_radius"]) == (F(4), F(9)),
                "precision-zero square")
        require(interval(r["maxima"]["ideal"]["hoeffding_kl_bound_value"]) == (F(0), F(2)),
                "outward division at precision zero")
        return {"radius_enclosure": ["2", "3"], "squared_enclosure": ["4", "9"]}
    case("zero_fractional_bits", "positive_cases", zero_fractional_bits)

    def one_dimension():
        args = base(d=1)
        args.update(gamma=small([8]), beta=small([2]), candidate_rows=small([3]))
        r = call(args)
        require(exact(r["pairs"][0]["q"]) == 0, "one-dimensional centered space is zero")
        exact_interval(r["maxima"]["ideal"]["radius"], F(6))
        return {"d": 1, "q": "0", "radius": "6"}
    case("one_dimensional_centered_space", "positive_cases", one_dimension)

    def refusal_family(fixtures):
        errors = [reject(arguments, fragment) for arguments, fragment in fixtures]
        return {"expected_refusals": len(fixtures), "errors": errors}

    args = base()
    args["gamma"] = words([0x7fc00001, 0])
    case("reject_nan", "rejection_families",
         lambda: refusal_family([(args, "non-finite F32")]))

    positive_inf, negative_inf = base(), base()
    positive_inf["gamma"] = words([0x7f800000, 0])
    negative_inf["candidate_rows"] = words([0xff800000, 0])
    case("reject_both_infinities", "rejection_families",
         lambda: refusal_family([(positive_inf, "non-finite F32"),
                                  (negative_inf, "non-finite F32")]))

    case("reject_dimension_domain", "rejection_families",
         lambda: refusal_family([(base(d=0), "d:"), (base(d=129), "d:"),
                                  (base(k=0), "k:"), (base(k=9), "k:")]))

    short, long = base(), base()
    short["gamma"] = short["gamma"][:-1]
    long["parent_rows"] += b"\x00"
    case("reject_exact_byte_lengths", "rejection_families",
         lambda: refusal_family([(short, "gamma:"), (long, "parent_rows:")]))

    mutable = base()
    mutable["gamma"] = bytearray(mutable["gamma"])
    case("reject_mutable_byte_input", "rejection_families",
         lambda: refusal_family([(mutable, "immutable bytes")]))

    duplicate, outside_alias = base(k=2), base()
    duplicate["edited_row_ids"] = (101, 101)
    outside_alias["edited_row_ids"] = (outside_alias["outside_row_id"],)
    case("reject_obvious_row_identity_aliases", "rejection_families",
         lambda: refusal_family([(duplicate, "row identities"),
                                  (outside_alias, "row identities")]))

    precision_fixtures = []
    for bits in (-1, 129, True):
        args = base()
        args["fractional_bits"] = bits
        precision_fixtures.append((args, "fractional_bits:"))
    case("reject_precision_domain", "rejection_families",
         lambda: refusal_family(precision_fixtures))

    type_fixtures = []
    for field, value in (("temperature", 1.0), ("feature_l2_error", 0.5),
                         ("logit_oscillation_error", False)):
        args = base()
        args[field] = value
        type_fixtures.append((args, "exact Fraction required"))
    case("reject_inexact_rational_inputs", "rejection_families",
         lambda: refusal_family(type_fixtures))

    temperature_fixtures = []
    for value in (F(0), F(-1)):
        args = base()
        args["temperature"] = value
        temperature_fixtures.append((args, "temperature: invalid sign"))
    case("reject_nonpositive_temperature", "rejection_families",
         lambda: refusal_family(temperature_fixtures))

    limits_fixtures = []
    for field in ("feature_l2_error", "logit_oscillation_error"):
        args = base()
        args[field] = F(-1)
        limits_fixtures.append((args, field + ": invalid sign"))
    huge = base()
    huge["temperature"] = F(1 << 513)
    limits_fixtures.append((huge, "rational input exceeds bit budget"))
    case("reject_error_sign_and_rational_budget", "rejection_families",
         lambda: refusal_family(limits_fixtures))


def main():
    started, cpu_started = time.monotonic(), time.process_time()
    require(len(sys.argv) == 4, "protocol, external SHA, output")
    protocol_path = Path(sys.argv[1])
    root = protocol_path.parent
    require(root.is_absolute() and root.resolve() == root, "canonical source directory")
    protocol_raw = read_regular(protocol_path, 65536)
    require(pin(protocol_raw)["sha256"] == sys.argv[2], "external protocol SHA")
    protocol = json.loads(protocol_raw)
    require(protocol["schema"] == "pft.layernorm-geometry-qualified-run.v1", "protocol schema")
    require(str(root) == protocol["task_root"], "frozen task root")
    out = Path(sys.argv[3])
    require(out == root / "actual_attempt1" and out.is_dir() and not out.is_symlink(),
            "owned create-only output directory")
    host = protocol["host"]
    executable = Path(sys.executable).resolve(strict=True)
    require(str(executable) == host["resolved_executable"]
            and pin(executable.read_bytes()) == host["executable_identity"], "fixed Python binary")
    require(platform.python_version() == host["python_version"] and sys.version == host["python_full"],
            "fixed Python patch build")
    require(platform.machine() == host["machine"] and sys.platform == "linux"
            and os.getuid() == host["uid"], "fixed host shape")
    require(hashlib.sha256(Path("/etc/machine-id").read_bytes()).hexdigest()
            == host["machine_id_sha256"], "host identity")
    limits = {
        "CPU": list(resource.getrlimit(resource.RLIMIT_CPU)),
        "AS": list(resource.getrlimit(resource.RLIMIT_AS)),
        "FSIZE": list(resource.getrlimit(resource.RLIMIT_FSIZE)),
        "NOFILE": list(resource.getrlimit(resource.RLIMIT_NOFILE)),
        "CORE": list(resource.getrlimit(resource.RLIMIT_CORE)),
    }
    require(limits == protocol["limits"] == {
        "CPU": [10, 12], "AS": [134217728, 134217728],
        "FSIZE": [2097152, 2097152], "NOFILE": [64, 64], "CORE": [0, 0]},
        "actual inherited bounded resource profile")
    require(sorted(os.sched_getaffinity(0)) == protocol["affinity"]
            and os.getpriority(os.PRIO_PROCESS, 0) == 15, "actual one-CPU/nice")

    sources = {}
    for name, identity in protocol["sources"].items():
        require(name == Path(name).name, "flat source path")
        raw = read_regular(root / name, 65536)
        require(pin(raw) == identity, "source identity " + name)
        sources[name] = raw
    require(set(sources) == {"exact_layernorm_geometry.py", "qualify_geometry.py", "run_once.py"},
            "exact source roster")
    counts = dict(cases_attempted=0, cases_validated=0, positive_cases=0, rejection_families=0,
                  geometry_attempts=0, geometry_results_returned=0, geometry_rejections_returned=0,
                  expected_rejections_validated=0, standalone_decoder_attempts=0,
                  standalone_decoder_results_returned=0, pair_records_returned=0,
                  coordinate_pair_visits_returned=0, isqrt_calls_returned=0, events_fsynced=0)
    rows, outputs = [], []
    result = {
        "schema": "pft.layernorm-geometry-qualification-result.v1",
        "status": "STARTED", "protocol_sha256": sys.argv[2],
        "pid": os.getpid(), "parent_pid": os.getppid(),
        "scope": "finite synthetic exact geometry; no real checkpoint, model, solver, or native kernel",
        "native_calls": 0, "LLM_loads": 0, "LLM_forwards": 0, "Gram_calls": 0, "solver_calls": 0,
        "actual_limits": limits, "affinity": sorted(os.sched_getaffinity(0)),
        "nice": os.getpriority(os.PRIO_PROCESS, 0),
    }
    ledger = (out / "CASE_EVENTS.jsonl").open("xb")
    def event(value):
        raw = canonical(value)
        require(len(raw) <= 4096, "bounded event")
        ledger.write(raw)
        ledger.flush()
        os.fsync(ledger.fileno())
        counts["events_fsynced"] += 1
    try:
        api = load_core(sources["exact_layernorm_geometry.py"], root / "exact_layernorm_geometry.py")
        run_suite(api, event, counts, rows, outputs)
        require(counts == protocol["expected_counts"], "complete exact finite qualification counts")
        require([row["case"] for row in rows] == protocol["case_ids"], "fixed ordered case roster")
        result["status"] = "PASSED"
    except BaseException as exc:
        result["status"] = "FAILED"
        result["failure"] = {"type": type(exc).__name__, "message": str(exc)[:1024]}
        try:
            event({"event": "FAILED", "counts": dict(counts), "failure": result["failure"]})
        except BaseException as write_error:
            result["failure_event_write_error"] = type(write_error).__name__
    finally:
        try:
            ledger.close()
        except BaseException as exc:
            result["status"] = "FAILED"
            result["ledger_close_error"] = type(exc).__name__

    source_bookends = True
    try:
        for name, identity in protocol["sources"].items():
            require(pin(read_regular(root / name, 65536)) == identity, "source bookend " + name)
        require(read_regular(protocol_path, 65536) == protocol_raw, "protocol bookend")
    except BaseException as exc:
        source_bookends = False
        result["status"] = "FAILED"
        result["bookend_error"] = {"type": type(exc).__name__, "message": str(exc)[:512]}
    forbidden = [name for name in sys.modules
                 if any(name == prefix or name.startswith(prefix + ".")
                        for prefix in ("torch", "numpy", "scipy", "sympy", "cvxpy"))]
    if forbidden:
        result["status"] = "FAILED"
    result.update(counts=counts, cases=rows, source_bookends_match=source_bookends,
                  forbidden_modules=forbidden, geometry_results_count=len(outputs),
                  entry_cpu_seconds_before_artifacts=time.process_time() - cpu_started,
                  entry_wall_seconds_before_artifacts=time.monotonic() - started,
                  max_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    try:
        result["ledger_identity"] = pin(read_regular(out / "CASE_EVENTS.jsonl", 1 << 20))
        result["geometry_results_identity"] = write_once(
            out / "GEOMETRY_RESULTS.json",
            {"schema": "pft.synthetic-geometry-results.v1", "results": outputs})
    except BaseException as exc:
        result["status"] = "FAILED"
        result["artifact_error"] = {"type": type(exc).__name__, "message": str(exc)[:512]}
        print(json.dumps({"status": "ARTIFACT_IO_FAILED", "counts": counts,
                          "error": type(exc).__name__}, sort_keys=True), file=sys.stderr)
    result["entry_cpu_seconds_before_result"] = time.process_time() - cpu_started
    result["entry_wall_seconds_before_result"] = time.monotonic() - started
    try:
        identity = write_once(out / "RESULT.json", result)
    except BaseException as exc:
        print(json.dumps({"status": "RESULT_IO_FAILED", "counts": counts,
                          "error": type(exc).__name__}, sort_keys=True), file=sys.stderr)
        return 2
    print(json.dumps({"status": result["status"], "counts": counts,
                      "result_identity": identity}, sort_keys=True))
    return 0 if result["status"] == "PASSED" else 1

if __name__ == "__main__":
    raise SystemExit(main())
