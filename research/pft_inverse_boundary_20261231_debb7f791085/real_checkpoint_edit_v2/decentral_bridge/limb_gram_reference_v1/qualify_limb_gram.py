"""One bounded qualification of the pinned Python limb Gram reference.

No model, encoder, native HIA, wire replacement, or physical distributed run.
The old V3 verifier is invoked before either real-record limb calculation.
"""
from fractions import Fraction
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import resource
import signal
import sys
import tempfile
import time
import zipfile

sys.dont_write_bytecode = True
for _name in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[_name] = "1"
STATE = {"phase": "entry", "v3_verification_attempted": 0,
         "v3_verification_returned": 0, "real_kernel_attempted": 0,
         "real_kernel_returned": 0, "real_entries_validated": 0,
         "synthetic_kernel_attempted": 0, "synthetic_kernel_returned": 0}
BASE = 1 << 31


def need(condition, message):
    if not condition:
        raise ValueError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def pinned_file(path, pin, cap):
    with Path(path).open("rb") as stream:
        raw = stream.read(cap + 1)
    need(len(raw) <= cap and len(raw) == pin["bytes"]
         and sha(raw) == pin["sha256"], "file identity: " + str(path))
    return raw


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":")) + "\n").encode()


def load_kernel(path, expected):
    raw = Path(path).read_bytes()
    need(len(raw) <= 16384 and sha(raw) == expected, "kernel identity")
    spec = importlib.util.spec_from_file_location("qualified_limb_kernel", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    need((module.BASE, module.LIMBS, module.MAX_ROWS, module.MAX_AUGMENTED_COLUMNS)
         == (1 << 31, 6, 32, 33), "kernel domain changed")
    return module


def decoded(item):
    sign, words = item
    need(type(sign) is int and sign in (-1, 0, 1), "noncanonical sign")
    need(type(words) is tuple and len(words) == 6
         and all(type(w) is int and 0 <= w < BASE for w in words),
         "noncanonical six-limb output")
    magnitude = sum(word << (31 * index) for index, word in enumerate(words))
    need((sign == 0) == (magnitude == 0), "zero normalization")
    return sign * magnitude


def check_oracle(weights, rows, output):
    width = len(rows[0])
    need(set(output) == {(j, k) for j in range(width) for k in range(j, width)},
         "incomplete upper triangle")
    checked = 0
    for (j, k), value in output.items():
        # Direct arbitrary-precision integer oracle: no limb helper is reused.
        expected = sum(n * row[j] * row[k] for n, row in zip(weights, rows))
        need(decoded(value) == expected, "integer oracle disagreement")
        checked += 1
    return checked


def measured(function):
    wall, cpu = time.monotonic(), time.process_time()
    value = function()
    return value, {"wall_seconds": time.monotonic() - wall,
                   "cpu_seconds": time.process_time() - cpu}


def kernel_call(kernel, weights, rows, real):
    prefix = "real" if real else "synthetic"
    STATE[prefix + "_kernel_attempted"] += 1
    result, cost = measured(lambda: kernel.augmented_gram(weights, rows))
    STATE[prefix + "_kernel_returned"] += 1
    output, counters = result
    m, k = len(weights), len(rows[0])
    need(counters["counts"]["gram_terms_completed"] == m * k * (k + 1) // 2,
         "returned term count")
    need(counters["counts"]["limb_multiply_steps_completed"] == m * (4 * k + 8 * k * (k + 1) // 2),
         "returned multiplication count")
    need(counters["counts"]["row_end_carries_stored"] == m * (2 * k + 4 * k * (k + 1) // 2),
         "returned carry count")
    need(counters["largest_signed64_temporary"] < (1 << 63), "temporary bound")
    return output, {"cost": cost, "kernel": counters}


def expect_rejection(function, label):
    try:
        function()
    except ValueError:
        return {"case": label, "rejected": True}
    raise AssertionError("accepted invalid case: " + label)


def synthetic_checks(kernel):
    STATE["phase"] = "synthetic"
    maximum_n, maximum_z = (1 << 52) - 1, (1 << 62) - 1
    positive = tuple((maximum_z,) * 33 for _ in range(32))
    signed = tuple(tuple(maximum_z if (i + j) % 2 else -maximum_z
                         for j in range(33)) for i in range(32))
    patterns = ((maximum_z, 1, maximum_z, 3),
                (maximum_z, -2, -maximum_z, -1),
                (maximum_z, 1, 0, -2))
    cancel = tuple(tuple(patterns[i][j % 4] for j in range(33))
                   if i < 3 else (0,) * 33 for i in range(32))
    cases = (
        ("maximum_domain_32_by_33", (maximum_n,) * 32, positive),
        ("zero_weights_32_by_33", (0,) * 32, signed),
        ("zero_sources_32_by_33", (maximum_n,) * 32, ((0,) * 33,) * 32),
        ("signed_cross_cancellation_32_by_33",
         (maximum_n,) * 3 + (0,) * 29, cancel))
    report = []
    for name, weights, rows in cases:
        output, costs = kernel_call(kernel, weights, rows, False)
        checked = check_oracle(weights, rows, output)
        if name.startswith("signed_cross"):
            need(decoded(output[0, 1]) == decoded(output[0, 3]) == 0,
                 "intended cancellation not exercised")
        report.append({"case": name, "all_entries_exact": True,
                       "entries_checked": checked, **costs})
    carries = []
    for left_width in (2, 4):
        counter = kernel.Counter()
        words = kernel.multiply((BASE - 1,) * left_width,
                                (BASE - 1,) * 2, counter)
        integer = sum(word << (31 * i) for i, word in enumerate(words))
        need(integer == (BASE ** left_width - 1) * (BASE ** 2 - 1),
             "row-end carry oracle")
        carries.append({"left_limbs": left_width, "right_limbs": 2,
                        "exact_product": True, "counts": counter.counts,
                        "largest_temporary": counter.largest_temporary})
    invalid = (
        ("empty_rows", (), ()),
        ("33_rows", (0,) * 33, ((0,),) * 33),
        ("zero_columns", (0,), ((),)),
        ("34_columns", (0,), ((0,) * 34,)),
        ("mismatched_rows", (0, 0), ((0,),)),
        ("ragged_rows", (0, 0), ((0,), (0, 0))),
        ("weights_not_tuple", [0], ((0,),)),
        ("rows_not_tuple", (0,), [(0,)]),
        ("row_not_tuple", (0,), ([0],)),
        ("negative_weight", (-1,), ((0,),)),
        ("weight_upper_boundary", (1 << 52,), ((0,),)),
        ("boolean_weight", (True,), ((0,),)),
        ("positive_source_upper_boundary", (0,), ((1 << 62,),)),
        ("negative_source_upper_boundary", (0,), ((-(1 << 62),),)),
        ("floating_source", (0,), ((0.0,),)),
        ("boolean_source", (0,), ((False,),)))
    rejected = [expect_rejection(lambda w=w, z=z: kernel.augmented_gram(w, z), name)
                for name, w, z in invalid]
    rejected.append(expect_rejection(
        lambda: kernel.add_magnitude((BASE - 1,) * 6,
                                    (1,) + (0,) * 5, kernel.Counter()),
        "six_limb_add_overflow_guard_outside_legal_gram_domain"))
    return {"cases": report, "row_end_carry_checks": carries,
            "expected_rejections": rejected,
            "helper_arbitrary_malformed_input_safety_claimed": False}


def exponent(value):
    denominator = value.denominator
    need(denominator > 0 and denominator & (denominator - 1) == 0,
         "non-dyadic source")
    return denominator.bit_length() - 1


def lift(observation, target, weights):
    augmented = tuple(row + (r,) for row, r in zip(observation, target))
    common = max(exponent(value) for row in augmented for value in row)
    common_weight = max(exponent(value) for value in weights)
    rows = tuple(tuple(value.numerator << (common - exponent(value))
                       for value in row) for row in augmented)
    integers_w = tuple(value.numerator << (common_weight - exponent(value))
                       for value in weights)
    need(all(0 <= value < (1 << 52) for value in integers_w),
         "strict lifted N domain")
    need(all(abs(value) < (1 << 62) for row in rows for value in row),
         "strict lifted Z domain")
    for rawrow, introw in zip(augmented, rows):
        need(all(Fraction(z, 1 << common) == a for z, a in zip(introw, rawrow)),
             "exact source lift")
    need(all(Fraction(n, 1 << common_weight) == w
             for n, w in zip(integers_w, weights)), "exact weight lift")
    return integers_w, rows, {"common_source_exponent": common,
        "common_weight_exponent": common_weight,
        "common_gram_exponent": 2 * common + common_weight,
        "maximum_source_bits": max(abs(z).bit_length() for row in rows for z in row),
        "maximum_weight_bits": max(n.bit_length() for n in integers_w)}


def compare_stat(output, exponent_value, stat):
    need(stat.sample_count == 28 and len(stat.normal_matrix) == 32
         and len(stat.normal_vector) == 32, "original statistic dimensions")
    denominator = 1 << exponent_value
    checked = 0
    for j in range(33):
        for k in range(j, 33):
            expected = (stat.normal_matrix[j][k] if k < 32 else
                        stat.normal_vector[j] if j < 32 else stat.constant)
            need(Fraction(decoded(output[j, k]), denominator) == expected,
                 "original Fraction statistic disagreement")
            checked += 1
    need(checked == 561, "expected all 561 augmented entries")
    STATE["real_entries_validated"] += checked
    return checked


def run(protocol_path):
    STATE["phase"] = "source_admission"
    protocol_raw = Path(protocol_path).read_bytes()
    need(len(protocol_raw) <= 65536, "protocol cap")
    protocol = json.loads(protocol_raw)
    need(protocol["schema"] == "pft.limb-gram-python-qualification.v1", "protocol schema")
    here = Path(__file__).resolve().parent
    need(sha(Path(__file__).read_bytes()) == protocol["checker_sha256"], "checker identity")
    kernel = load_kernel(here / "limb_gram.py", protocol["kernel_sha256"])
    need(sys.version.split()[0] == protocol["python_version"], "Python patch")
    archive_raw = pinned_file(protocol["archive"]["path"], protocol["archive"], 524288)
    archive = zipfile.ZipFile(io.BytesIO(archive_raw))
    entries = archive.infolist()
    need(len(entries) <= 32 and sum(x.file_size for x in entries) <= 2 * 1024 ** 2,
         "archive expanded bound")
    need(len({x.filename for x in entries}) == len(entries), "archive duplicate")
    original_raw = archive.read("PROTOCOL.json")
    need(sha(original_raw) == protocol["original_protocol_sha256"], "original protocol")
    original = json.loads(original_raw)
    need(original["schema"] == "pft.same-new-basis-dyadic-actual-protocol.v1",
         "original schema")
    need(len(original["sources"]) == 10, "ten original source identities")
    source_raw = {}
    for row in original["sources"]:
        name = "sources/" + row["root"] + "/" + row["name"]
        raw = archive.read(name)
        need(len(raw) == row["bytes"] and sha(raw) == row["sha256"],
             "original source pin: " + name)
        need(row["root"] in ("original", "new") and
             not Path(row["name"]).is_absolute() and ".." not in Path(row["name"]).parts,
             "source path")
        source_raw[name] = raw
    raw_parents = {}
    need(set(original["parents"]) == {"configured_parent", "latest_retained"},
         "two frozen parents")
    for parent, pins in original["parents"].items():
        need(set(pins) == {"projected_raw.private.npz", "context.private.json",
                          "stat.private.json"}, "three raw files per parent")
        raw_parents[parent] = {}
        for suffix, pin in pins.items():
            raw = archive.read("inputs/" + parent + "." + suffix)
            need(len(raw) == pin["bytes"] and sha(raw) == pin["sha256"],
                 "original raw pin")
            raw_parents[parent][suffix] = raw
    archive.close()
    report = {"schema": "pft.limb-gram-python-qualification-result.v1",
              "protocol_sha256": sha(protocol_raw),
              "checker_sha256": protocol["checker_sha256"],
              "kernel_sha256": protocol["kernel_sha256"],
              "original_archive_sha256": sha(archive_raw),
              "original_protocol_sha256": sha(original_raw),
              "source_files_pinned": len(source_raw), "raw_files_pinned": 6,
              "parents": {}, "native_hia_execution": False,
              "native_hia_calls": 0, "physical_distributed_workers": 0,
              "new_model_loads": 0, "new_model_forwards": 0, "new_encoder_forwards": 0,
              "wire_replacement_qualified": False, "cloud_profile_qualified": False,
              "q224_problem_qualified": False, "basis_quality_revalidated_here": False,
              "model_edit_accepted": False, "speedup_claimed": False,
              "arithmetic_scope": "Python kernel and source verification only; no transport/worker/HIA",
              "counts_scope": "attempts before call; returned after complete kernel; validated after all corresponding equalities",
              "limits": {"cpu_seconds": [30, 31], "internal_wall_seconds": 60,
                         "external_timeout_seconds": 65, "address_space_bytes": 2 * 1024 ** 3,
                         "file_size_bytes": 8 * 1024 ** 2,
                         "affinity": sorted(os.sched_getaffinity(0)), "threads": 1}}
    report["synthetic"] = synthetic_checks(kernel)
    payload = {"schema": "pft.limb-gram-private-lifted-payload.v1", "parents": {},
               "kernel_sha256": protocol["kernel_sha256"],
               "original_archive_sha256": sha(archive_raw)}
    with tempfile.TemporaryDirectory(prefix="limb-frozen-sources-") as directory:
        source_root = Path(directory)
        for name, raw in source_raw.items():
            target = source_root / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(raw)
        typed = source_root / "sources/original/decentral_bridge/references/typed"
        gram = source_root / "sources/original/decentral_bridge/source_gram_v2"
        new = source_root / "sources/new"
        names = ("canonical_wire", "contexts", "data_axis", "exact_reference",
                 "limits_work", "records", "source_gram", "dyadic_gram")
        need(not any(name in sys.modules for name in names), "unexpected preloaded source module")
        sys.path[:0] = [str(typed), str(gram), str(new)]
        import numpy as np
        need(np.__version__ == protocol["numpy_version"] == original["numpy_version"],
             "NumPy version")
        from canonical_wire import decode_context
        from dyadic_gram import decode_verify_dyadic_stat
        import limits_work
        for name in names:
            module_path = Path(sys.modules[name].__file__).resolve()
            expected_path = (gram / (name + ".py") if name == "source_gram" else
                             new / (name + ".py") if name == "dyadic_gram" else
                             typed / (name + ".py"))
            need(module_path == expected_path.resolve(), "module origin: " + name)
        limits = {key: getattr(limits_work, key) for key in original["typed_limits"]}
        need(limits == original["typed_limits"] == protocol["typed_limits"],
             "unchanged original Typed limits")
        report["typed_limits"] = limits
        report["software"] = {"python": sys.version.split()[0], "numpy": np.__version__}
        for parent, raw in raw_parents.items():
            STATE["phase"] = "real_source:" + parent
            pins = original["parents"][parent]
            context_trace = {}
            context, context_cost = measured(lambda: decode_context(
                raw["context.private.json"], pins["context.private.json"]["sha256"],
                context_trace))
            need(context.regularizer == 0 and all(p == 0 for p in context.prior_point),
                 "original zero-prior data-only qualification")
            with np.load(io.BytesIO(raw["projected_raw.private.npz"]), allow_pickle=False) as data:
                need(set(data.files) == {"observation", "target", "global_weights"},
                     "raw NPZ keys")
                aa, rr, ww = (data[name] for name in ("observation", "target", "global_weights"))
                need(aa.shape == (28, 32) and rr.shape == ww.shape == (28,), "real dimensions")
                need(all(v.dtype == np.float64 and np.isfinite(v).all() for v in (aa, rr, ww))
                     and (ww >= 0).all(), "finite nonnegative raw source")
                observation = tuple(tuple(Fraction.from_float(float(x)) for x in row)
                                    for row in aa)
                target = tuple(Fraction.from_float(float(x)) for x in rr)
                weights = tuple(Fraction.from_float(float(x)) for x in ww)
            source_trace = {}
            STATE["v3_verification_attempted"] += 1
            stat, verifier_cost = measured(lambda: decode_verify_dyadic_stat(
                context, raw["stat.private.json"], pins["stat.private.json"]["sha256"],
                observation, target, weights, source_trace))
            STATE["v3_verification_returned"] += 1
            STATE["phase"] = "strict_lift:" + parent
            (integers_w, rows, exponents), lift_cost = measured(
                lambda: lift(observation, target, weights))
            for key in ("common_source_exponent", "common_weight_exponent", "common_gram_exponent"):
                need(exponents[key] == source_trace["counts"][key], "original lift convention")
            STATE["phase"] = "28_real_rows:" + parent
            output, cost28 = kernel_call(kernel, integers_w, rows, True)
            checked28 = compare_stat(output, exponents["common_gram_exponent"], stat)
            STATE["phase"] = "four_zero_padding:" + parent
            padded, cost32 = kernel_call(kernel, integers_w + (0,) * 4,
                                        rows + ((0,) * 33,) * 4, True)
            checked32 = compare_stat(padded, exponents["common_gram_exponent"], stat)
            need(padded == output, "canonical zero-padding invariance")
            encoded_output = [[j, k, sign, list(words)]
                              for (j, k), (sign, words) in sorted(output.items())]
            private = {"integer_weights": [str(x) for x in integers_w],
                       "signed_augmented_rows": [[str(x) for x in row] for row in rows],
                       "upper_triangle": encoded_output, "exponents": exponents,
                       "original_source_pins": pins}
            payload["parents"][parent] = private
            report["parents"][parent] = {
                "status": "ALL_561_ORIGINAL_FRACTIONS_EQUAL",
                "original_source_pins": pins, "source_verified_before_kernel": True,
                "global_weights_unchanged": True, "prior_applied_by_this_kernel": False,
                "actual_source_rows": 28, "coordinate_columns": 32, "augmented_columns": 33,
                "padded_test_real_rows": 28, "padded_test_added_zero_rows": 4,
                "padding_submitted_to_typed_roster": False,
                "exponents_and_bits": exponents,
                "source_context": {"cost": context_cost, "trace": context_trace},
                "source_v3_verifier": {"cost": verifier_cost, "trace": source_trace},
                "independent_lift_cost": lift_cost,
                "real28": {"entries_checked": checked28, **cost28},
                "padding32": {"entries_checked": checked32, **cost32},
                "same_canonical_limb_output_after_zero_padding": True,
                "private_lift_and_limb_payload_sha256": sha(canonical(private))}
        sys.path[:3] = []
    need("torch" not in sys.modules, "Torch unexpectedly imported")
    need(STATE["v3_verification_returned"] == 2 and STATE["real_kernel_returned"] == 4
         and STATE["real_entries_validated"] == 2244, "completion counts")
    STATE["phase"] = "complete"
    report["passed"] = True
    report["torch_imported"] = False
    return report, payload


def main():
    need(len(sys.argv) == 4, "usage: checker protocol result payload")
    resource.setrlimit(resource.RLIMIT_CPU, (30, 31))
    resource.setrlimit(resource.RLIMIT_AS, (2 * 1024 ** 3, 2 * 1024 ** 3))
    resource.setrlimit(resource.RLIMIT_FSIZE, (8 * 1024 ** 2, 8 * 1024 ** 2))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    def expired(signum, frame):
        raise TimeoutError("qualification wall limit")
    signal.signal(signal.SIGALRM, expired)
    signal.alarm(60)
    started, cpu = time.monotonic(), time.process_time()
    code = 0
    try:
        result, payload = run(Path(sys.argv[1]))
        payload_raw = canonical(payload)
        need(len(payload_raw) <= 2 * 1024 ** 2, "private payload cap")
        with Path(sys.argv[3]).open("xb") as stream:
            stream.write(payload_raw)
        result["private_payload_bytes"] = len(payload_raw)
        result["private_payload_sha256"] = sha(payload_raw)
    except BaseException as error:
        code = 1
        result = {"schema": "pft.limb-gram-python-qualification-failure.v1",
                  "passed": False, "error_type": type(error).__name__,
                  "error": str(error)[:1024], "new_model_loads": 0,
                  "new_model_forwards": 0, "new_encoder_forwards": 0,
                  "native_hia_calls": 0, "physical_distributed_workers": 0}
    result["observed_counts"] = dict(STATE)
    result["total_cost"] = {"wall_seconds": time.monotonic() - started,
                           "cpu_seconds": time.process_time() - cpu,
                           "peak_rss_bytes": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024}
    result_raw = (json.dumps(result, sort_keys=True, indent=2) + "\n").encode()
    try:
        need(len(result_raw) <= 1024 ** 2, "result cap")
        with Path(sys.argv[2]).open("xb") as stream:
            stream.write(result_raw)
    except BaseException as write_error:
        code = 1
        fallback = {"terminal_write_failed": type(write_error).__name__,
                    "passed_before_write": result.get("passed"),
                    "observed_counts": STATE, "cost": result["total_cost"]}
        os.write(2, canonical(fallback)[:4096])
    signal.alarm(0)
    print(json.dumps({"passed": result["passed"], "exit_code": code,
                      "observed_counts": STATE, "total_cost": result["total_cost"]}))
    return code


if __name__ == "__main__":
    raise SystemExit(main())
