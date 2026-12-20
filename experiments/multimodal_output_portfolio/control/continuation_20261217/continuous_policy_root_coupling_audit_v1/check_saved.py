"""Independent saved-data verification; never imports or invokes any solver."""
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import stat
import struct
import sys
import time
from fractions import Fraction as F

START = time.monotonic()
COUNTS = {"checks": 0, "rational_operations": 0}
PINS, FILES = [], []
UNSEALED = False
MATRIX_SHA = "2e1cb8291c3f1f41fc80e581801d106eca3645c997f2d63ad281a408bdf01a79"
FEATURE_SHA = "a8b54b61cb1f46234b41c2bd147f884aead4e43347a6b59d6fac46b077464fb6"


class Invalid(Exception):
    pass


class Limit(Exception):
    pass


def require(ok, label):
    COUNTS["checks"] += 1
    if not ok:
        raise Invalid(label)


def clock(seal=False):
    if time.monotonic() - START > (27 if seal else 25) or time.process_time() > (19 if seal else 18):
        raise Limit("time")
    if COUNTS["rational_operations"] > 500000:
        raise Limit("operation_cap")


def bounded(v, bits=4096):
    if max(abs(v.numerator).bit_length(), v.denominator.bit_length()) > bits:
        raise Limit("rational_bits")
    return v


def operation(a, b, sign):
    clock()
    COUNTS["rational_operations"] += 1
    bounded(a); bounded(b)
    if sign == "*":
        n, d = a.numerator * b.numerator, a.denominator * b.denominator
    else:
        if max(abs(a.numerator).bit_length() + b.denominator.bit_length(), abs(b.numerator).bit_length() + a.denominator.bit_length()) + 1 > 8192:
            raise Limit("temporary_bits")
        n, d = a.numerator * b.denominator + sign * b.numerator * a.denominator, a.denominator * b.denominator
    if max(abs(n).bit_length(), abs(d).bit_length()) > 8192:
        raise Limit("temporary_bits")
    return bounded(F(n, d))


def plus(a, b):
    return operation(a, b, 1)


def minus(a, b):
    return operation(a, b, -1)


def times(a, b):
    return operation(a, b, "*")


def sumq(values):
    v = F(0)
    for x in values:
        v = plus(v, x)
    return v


def rational(v, bits=4096):
    require(type(v) is list and len(v) == 2 and all(type(t) is str for t in v), "fraction_shape")
    if any(len(t) > 1236 for t in v):
        raise Limit("fraction_lexeme_length")
    n, d = map(int, v)
    require(d > 0 and str(n) == v[0] and str(d) == v[1], "canonical_tokens")
    q = bounded(F(n, d), bits)
    require(q.numerator == n and q.denominator == d, "reduced_fraction")
    return q


def pair(v):
    return [str(v.numerator), str(v.denominator)]


def pairs(v):
    return [pair(x) for x in v]


def canonical(v):
    return (json.dumps(v, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()


def decode(raw):
    return json.loads(raw, parse_constant=lambda s: (_ for _ in ()).throw(Invalid("nonfinite_json")))


def read(pin):
    require(type(pin) is dict and set(pin) == {"path", "bytes", "sha256"}, "pin_fields")
    require(type(pin["bytes"]) is int and 0 <= pin["bytes"] <= 1048576, "pin_size")
    p = Path(pin["path"])
    st = p.lstat()
    require(p.is_absolute() and stat.S_ISREG(st.st_mode) and st.st_size == pin["bytes"], "regular_pin")
    with p.open("rb") as f:
        raw = f.read(1048577)
    after = p.lstat()
    require((st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns) == (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns), "stable_input")
    require(len(raw) == pin["bytes"] and hashlib.sha256(raw).hexdigest() == pin["sha256"], "input_identity")
    PINS.append(pin)
    return raw


def word_value(word):
    sign, exponent, mantissa = -1 if word >> 31 else 1, (word >> 23) & 255, word & 0x7fffff
    require(exponent != 255, "finite_f32")
    if exponent == 0:
        return F(sign * mantissa, 1 << 149)
    numerator, shift = sign * ((1 << 23) + mantissa), exponent - 150
    return F(numerator << shift) if shift >= 0 else F(numerator, 1 << -shift)


def reconstruct(matrix, features):
    roots = [r for r in features["nodes"] if r["node"] == 0]
    require(len(roots) == 8 and [r["context"] for r in roots] == list(range(8)), "eight_roots")
    values = []
    for root in roots:
        raw = bytes.fromhex(root["feature_f32_hex"])
        require(len(raw) == 88, "22_actual_f32_words")
        words = struct.unpack("<22I", raw)
        require(words[16:] == (0x3f800000, 0, 0x3f800000, 0x3f800000, 0x3f800000, 0x3f800000), "root_budget_masks")
        h = [word_value(w) for w in words[:16]]
        require(h == [rational(v, 512) for v in root["reduced_feature18"][:16]], "independent_word_fraction_binding")
        values.append(h)
    extra, bounds = [], []
    for c in range(8):
        for d in range(c + 1, 8):
            distance = sumq(abs(minus(values[c][k], values[d][k])) for k in range(16))
            bound = times(F(33, 16), distance)
            bounds.append({"contexts": [c, d], "h16_l1": pair(distance), "q_coordinate_bound": pair(bound)})
            for action in range(5):
                for direction in (1, -1):
                    extra.append({"kind": "shared_root_lipschitz", "contexts": [c, d], "action": action, "sign": direction,
                                  "rhs": pair(-bound), "terms": [[45 * c + action, str(direction), "1"], [45 * d + action, str(-direction), "1"]]})
    require(len(extra) == 280, "280_reconstructed_rows")
    expected = dict(matrix)
    expected["schema"] = "hepta.continuous-policy-root-coupling.matrix.v1"
    expected["F"] = matrix["F"] + extra
    expected["base_matrix_sha256"] = MATRIX_SHA
    expected["root_coupling"] = {"coefficient": ["33", "16"], "pairs": bounds, "new_rows": 280,
                               "scope": "necessary exact-real box4 head constraints; no general F32 error theorem"}
    expected["global_common_slack_aggregation"] = "one coupled global LP; not minimum of independent root optima"
    return expected, extra, bounds


def row(raw):
    terms = {}
    for j, n, d in raw["terms"]:
        require(type(j) is int and 0 <= j < 360 and j not in terms, "matrix_index")
        terms[j] = rational([n, d], 512)
    require(list(terms) == sorted(terms), "ordered_matrix_terms")
    return terms, rational(raw["rhs"], 512)


def dot(coefficients, x):
    return sumq(times(v, x[j]) for j, v in coefficients.items())


def vector(raw, length, bits=4096):
    require(type(raw) is list and len(raw) == length, "vector_length")
    return [rational(v, bits) for v in raw]


def verify(request):
    fields = {"schema", "source", "original_matrix", "features", "baseline", "executed_source", "executed_input", "normal", "actual", "output"}
    require(set(request) == fields and request["schema"] == "hepta.root-coupling-independent-audit.request.v1", "request_schema")
    require(request["source"]["path"] == str(Path(__file__).resolve()), "checker_source_path")
    read(request["source"])
    originals = {name: read(request[name]) for name in ("original_matrix", "features", "baseline", "executed_source", "executed_input", "normal")}
    require(hashlib.sha256(originals["original_matrix"]).hexdigest() == MATRIX_SHA, "original_matrix_identity")
    require(hashlib.sha256(originals["features"]).hexdigest() == FEATURE_SHA, "original_features_identity")
    expected_names = {"ADMISSION.json", "COUPLED_MATRIX.json", "COUPLING.json", "NUMERICAL.json", "EXACT_CERTIFICATE.json", "RESULT.json", "RECEIPT.json", "MANIFEST.json"}
    require(set(request["actual"]) == expected_names, "eight_actual_pins")
    actual = {name: read(request["actual"][name]) for name in sorted(expected_names)}
    manifest = decode(actual["MANIFEST.json"])
    require(manifest["manifest_excludes_itself"] is True and len(manifest["files"]) == 7, "actual_manifest_shape")
    require({f["name"] for f in manifest["files"]} == expected_names - {"MANIFEST.json"}, "actual_manifest_namespace")
    for f in manifest["files"]:
        raw = actual[f["name"]]
        require(f["bytes"] == len(raw) and f["sha256"] == hashlib.sha256(raw).hexdigest(), "actual_manifest_member")
        require(f["git_blob"] == hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest(), "actual_manifest_git")
    admission, receipt, result = [decode(actual[n]) for n in ("ADMISSION.json", "RECEIPT.json", "RESULT.json")]
    require(admission["source"] == request["executed_source"] and admission["request_sha256"] == hashlib.sha256(originals["executed_input"]).hexdigest(), "actual_source_and_request_binding")
    require(all(request[k] in admission["input_pins"] for k in ("original_matrix", "features", "baseline")), "actual_original_input_binding")
    require(receipt["input_pins"] == admission["input_pins"] and receipt["input_before_after_verified"] is True, "recorded_input_postimages")
    normal = decode(originals["normal"])
    terminal = decode(normal["terminal"]["output"])
    require(normal["terminal"]["exit_code"] == 0 and terminal["exit_code"] == 0 and terminal["primary"]["exit_code"] == 0 and terminal["publication_complete"] is True, "normal_terminal_complete0")
    require(terminal["files"] == 8 and terminal["bytes"] == sum(len(v) for v in actual.values()), "normal_terminal_publication_counts")
    expected_command = admission["runtime"]["executable"] + " -I -B -u " + request["executed_source"]["path"] + " < " + request["executed_input"]["path"]
    require(normal["request"]["cmd"] == expected_command, "normal_actual_command")
    require(receipt["complete"] is True and receipt["status"] == result["status"] == terminal["status"] == "COUPLED_LP_PROPOSAL_AND_EXACT_CHECKS_COMPLETE", "actual_status_agrees")
    for key in ("solver_calls_entered", "solver_calls_returned", "numerical_records_saved", "global_certificates_saved"):
        require(receipt["counts"][key] == result["counts"][key] == terminal["primary"]["counts"][key] == 1, "one_recorded_call:" + key)
    matrix = decode(originals["original_matrix"])
    require((len(matrix["variables"]), len(matrix["E"]), len(matrix["F"]), len(matrix["A"])) == (360, 232, 1832, 24), "original_matrix_sizes")
    rebuilt, extra, bounds = reconstruct(matrix, decode(originals["features"]))
    require(canonical(rebuilt) == actual["COUPLED_MATRIX.json"], "full_coupled_matrix_byte_reconstruction")
    digest = hashlib.sha256(actual["COUPLED_MATRIX.json"]).hexdigest()
    require(digest == admission["coupled_matrix_sha256"] == result["coupled_matrix_sha256"], "coupled_identity")
    E, G, A = [[row(r) for r in rebuilt[k]] for k in ("E", "F", "A")]
    require((len(E), len(G), len(A)) == (232, 2112, 24), "final_row_sizes")
    require(sum(r["kind"] == "quality" for r in rebuilt["F"]) == 32, "all_original_quality_rows")
    d = vector(matrix["layers"]["binary64_margin_counterpart"], 24, 512)
    cert = decode(actual["EXACT_CERTIFICATE.json"])
    require(cert["coupled_matrix_sha256"] == digest and cert["row_counts"] == [232, 2112, 24] and cert["layer"] == "binary64_margin_counterpart", "certificate_scope")
    p, dual = cert["primal"], cert["dual"]
    require(dual is not None, "fixed_actual_dual_present")
    u, tau = vector(p["occupancy"], 360, 512), rational(p["tau"], 512)
    require(all(v >= 0 for v in u), "primal_nonnegative")
    e = [minus(dot(c, u), rhs) for c, rhs in E]
    g = [minus(dot(c, u), rhs) for c, rhs in G]
    a = [minus(dot(c, u), rhs) for (c, _), rhs in zip(A, d)]
    require(all(v == 0 for v in e) and all(v >= 0 for v in g), "all_primal_E_F")
    require(tau == min(a) and all(v >= tau for v in a), "all_primal_A")
    require(p["E_residuals"] == pairs(e) and p["F_slacks"] == pairs(g) and p["A_minus_d"] == pairs(a), "recorded_primal_residuals")
    y, z, lam = vector(dual["y"], 232, 512), vector(dual["z"], 2112, 512), vector(dual["lambda"], 24, 512)
    require(all(v >= 0 for v in z + lam) and sumq(lam) == 1, "dual_signs_and_one_global_lambda_mass")
    w = []
    for j in range(360):
        left = sumq(times(coeff[j], y[i]) for i, (coeff, _) in enumerate(E) if j in coeff)
        right = sumq(times(coeff[j], z[i]) for i, (coeff, _) in enumerate(G) if j in coeff)
        right = plus(right, sumq(times(coeff[j], lam[i]) for i, (coeff, _) in enumerate(A) if j in coeff))
        w.append(minus(left, right))
    require(all(v >= 0 for v in w) and dual["column_slacks"] == pairs(w), "all_360_independent_dual_columns")
    B = minus(minus(sumq(times(rhs, y[i]) for i, (_, rhs) in enumerate(E)),
                    sumq(times(rhs, z[i]) for i, (_, rhs) in enumerate(G))), sumq(times(rhs, lam[i]) for i, rhs in enumerate(d)))
    require(B == rational(dual["upper"]), "exact_global_dual_objective")
    identity_rhs = plus(plus(sumq(times(u[j], w[j]) for j in range(360)), sumq(times(z[i], g[i]) for i in range(2112))),
                        sumq(times(lam[i], minus(a[i], tau)) for i in range(24)))
    require(minus(B, tau) == identity_rhs and identity_rhs >= 0, "weak_duality_full_residual_identity")
    require(result["lower"] == pair(tau) and result["upper"] == pair(B) and result["gap"] == pair(minus(B, tau)), "result_exact_bounds")
    require(result["exact_outer_optimum_closed"] == (B == tau) and result["exact_margin_outer_feasible"] == (True if tau >= 0 else None)
            and result["exact_margin_outer_infeasible"] == (True if B < 0 else None), "result_conclusion_directions")
    require(result["shared115_feasibility"] is None and result["actual_float_gate_feasibility"] is None and result["actual_float_error_bound"] is None
            and result["global_mean_factor_applied"] is False, "no_sharedNN_float_or_mean_claim")
    base = vector(decode(originals["baseline"])["occupancy"], 360, 512)
    base_g = [minus(dot(c, base), rhs) for c, rhs in G]
    require(all(v >= 0 for v in base_g) and all(dot(c, base) == rhs for c, rhs in E), "baseline_actual_coupled_feasibility")
    coupling = decode(actual["COUPLING.json"])
    require(coupling["rows"] == extra and coupling["description"] == rebuilt["root_coupling"] and coupling["baseline_slacks"] == pairs(base_g[1832:]), "saved_coupling_rows_and_baseline")
    repair = cert["dual_reconstruction"]
    eps = vector(repair["epsilons_per_root"], 8)
    before = vector(repair["columns_before_repair"], 360)
    require(all(eps[c] == max(F(0), -min(before[c * 45:c * 45 + 45])) for c in range(8)), "each_minimal_repair_epsilon")
    require(w == [plus(before[j], times(F(2) if j % 45 == 4 else F(1), eps[j // 45])) for j in range(360)], "repair_column_pattern")
    increment = times(F(2), sumq(eps))
    require(minus(B, rational(repair["upper_before_repair"])) == increment and repair["upper_increment"] == pair(increment), "repair_objective_increment")
    return {"schema": "hepta.root-coupling-independent-audit.report.v1", "coupled_matrix_sha256": digest,
            "rebuilt_root_pairs": bounds, "original_matrix_fully_retained": True, "new_rows": 280,
            "primal_E_residuals": pairs(e), "primal_F_slacks": pairs(g), "primal_A_minus_d": pairs(a),
            "dual_column_slacks": pairs(w), "lower": pair(tau), "upper": pair(B), "gap": pair(minus(B, tau)),
            "weak_duality_residual_sum": pair(identity_rhs), "repair_upper_increment": pair(increment),
            "recorded_actual_runtime": receipt["runtime"], "recorded_actual_CPU_seconds": receipt["CPU_seconds"],
            "recorded_actual_wall_seconds": receipt["wall_seconds"], "shared115_feasibility": None,
            "solver_model_exp_log_rank_invocations_by_checker": 0}


def publish(directory, name, obj):
    global UNSEALED
    clock(seal=True)
    require(not UNSEALED, "unsealed_prefix")
    raw = canonical(obj)
    if len(raw) > 1048576 or sum(p["bytes"] for p in FILES) + len(raw) > 2 * 1048576:
        raise Limit("output_bytes")
    UNSEALED = True
    with (directory / name).open("xb") as f:
        require(f.write(raw) == len(raw), "complete_write")
        f.flush(); os.fsync(f.fileno())
    require((directory / name).read_bytes() == raw, "publication_readback")
    FILES.append({"name": name, "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
                  "git_blob": hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()})
    UNSEALED = False


def limits():
    require(sys.platform == "linux" and sys.implementation.name == "cpython" and sys.version_info[:3] == (3, 12, 16) and sys.flags.isolated and sys.dont_write_bytecode, "frozen_stdlib_python")
    for kind, soft, hard in ((resource.RLIMIT_CPU, 20, 21), (resource.RLIMIT_AS, 268435456, 268435456),
                             (resource.RLIMIT_FSIZE, 1048576, 1048576), (resource.RLIMIT_NOFILE, 64, 64)):
        old = resource.getrlimit(kind)
        hard = hard if old[1] == resource.RLIM_INFINITY else min(hard, old[1])
        soft = min(soft, hard) if old[0] == resource.RLIM_INFINITY else min(soft, hard, old[0])
        resource.setrlimit(kind, (soft, hard))
    affinity = os.sched_getaffinity(0)
    require(bool(affinity), "affinity")
    os.sched_setaffinity(0, {min(affinity)})
    nice = os.getpriority(os.PRIO_PROCESS, 0)
    if nice < 15:
        os.nice(15 - nice)
    signal.signal(signal.SIGALRM, signal.SIG_DFL)
    signal.alarm(28)


def main():
    directory, owned, status, reason, exit_code = None, False, "UNKNOWN_PREFIX", None, 1
    try:
        limits()
        raw = sys.stdin.buffer.read(16385)
        require(len(raw) <= 16384, "request_cap")
        request = decode(raw)
        directory = Path(request["output"])
        require(directory.is_absolute() and not directory.exists() and not directory.is_symlink(), "new_output")
        directory.mkdir(mode=0o700)
        owned = True
        report = verify(request)
        require(sum(p["bytes"] for p in PINS) <= 4 * 1048576, "total_input_payload_cap")
        for pin in PINS:
            p = Path(pin["path"])
            st = p.lstat()
            require(stat.S_ISREG(st.st_mode) and st.st_size == pin["bytes"], "input_after_regular_size")
            with p.open("rb") as f:
                content = f.read(pin["bytes"] + 1)
            require(len(content) == pin["bytes"] and hashlib.sha256(content).hexdigest() == pin["sha256"], "input_after_sha")
        report["input_pins"] = PINS
        report["counts"] = dict(COUNTS)
        publish(directory, "REPORT.json", report)
        status, exit_code = "SAVED_COUPLED_LP_CERTIFICATE_VERIFIED", 0
    except Invalid as exc:
        status, reason = "REJECTED_SAVED_DATA", str(exc)
    except (Limit, MemoryError) as exc:
        status, reason = "UNKNOWN_RESOURCE_LIMIT", type(exc).__name__ + ":" + str(exc)
    except OSError as exc:
        status, reason = "UNKNOWN_IO", type(exc).__name__ + ":" + str(exc)
    except Exception as exc:
        status, reason = "UNKNOWN_IMPLEMENTATION", type(exc).__name__ + ":" + str(exc)
    primary = {"status": status, "reason": reason, "exit_code": exit_code, "counts": dict(COUNTS)}
    complete = False
    try:
        if not owned or UNSEALED:
            raise Limit("publication_not_sealable")
        publish(directory, "FINAL.json", {"schema": "hepta.root-coupling-independent-audit.final.v1", **primary,
                  "passed": exit_code == 0, "CPU_seconds": time.process_time(), "wall_seconds": time.monotonic() - START,
                  "solver_source_imports": 0, "solver_model_exp_log_rank_calls": 0,
                  "fraction_counter_scope": "explicit checked arithmetic wrappers only", "cgroup_enforced": False,
                  "normal_exit0_and_full_manifest_required": True})
        publish(directory, "MANIFEST.json", {"schema": "hepta.root-coupling-independent-audit.manifest.v1", "files": list(FILES), "manifest_excludes_itself": True})
        require({p.name for p in directory.iterdir()} == {f["name"] for f in FILES}, "sealed_namespace")
        require(exit_code != 0 or len(FILES) == 3, "three_complete_outputs")
        complete = True
    except Exception as exc:
        status, reason, exit_code = "UNKNOWN_PUBLICATION_PREFIX", type(exc).__name__ + ":" + str(exc), 1
    signal.alarm(0)
    print(json.dumps({"status": status, "reason": reason, "primary": primary, "exit_code": exit_code,
                      "publication_complete": complete, "files": len(FILES), "bytes": sum(p["bytes"] for p in FILES)}, sort_keys=True))
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
