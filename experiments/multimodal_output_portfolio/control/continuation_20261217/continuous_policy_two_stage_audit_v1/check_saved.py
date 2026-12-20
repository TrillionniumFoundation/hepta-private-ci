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


def vector(raw, length, bits=4096):
    require(type(raw) is list and len(raw) == length, "vector_length")
    return [rational(v, bits) for v in raw]


def parse_row(raw):
    terms = {}
    for j, n, d in raw["terms"]:
        require(type(j) is int and 0 <= j < 360 and j not in terms, "row_index")
        terms[j] = rational([n, d], 512)
    return terms, rational(raw["rhs"], 512)


def dot(coefficients, values):
    return sumq(times(coefficient, values[j]) for j, coefficient in coefficients.items())


def direct_coefficients(terms, rhs):
    out = [F(0)] * 25
    out[0] = -rhs
    for index, value in terms.items():
        node, action = divmod(index % 45, 5)
        if node == 0:
            if action < 4:
                out[1 + action] = plus(out[1 + action], value)
            else:
                out[0] = plus(out[0], value)
                for a in range(4):
                    out[1 + a] = minus(out[1 + a], value)
        else:
            a = (node - 1) // 2
            half = times(value, F(1, 2))
            if action < 4:
                out[9 + 4 * a + action] = plus(out[9 + 4 * a + action], half)
            else:
                out[1 + a] = plus(out[1 + a], half)
                for b in range(4):
                    out[9 + 4 * a + b] = minus(out[9 + 4 * a + b], half)
    return out


def exact_repair(raw):
    require(len(raw) == 5 and sumq(raw) == 1, "normalized_raw_q")
    base = F(154, 5)
    factor = F(1)
    for i in range(5):
        for j in range(5):
            if i != j:
                slack = minus(minus(times(F(240), raw[j]), times(F(16), raw[i])), F(14))
                if slack < 0:
                    factor = min(factor, bounded(base / (base - slack)))
    if factor < 1:
        factor = times(factor, F((1 << 40) - 1, 1 << 40))
    q = [plus(F(1, 5), times(factor, minus(v, F(1, 5)))) for v in raw]
    return q, factor


def verify(request):
    require(set(request) == {"schema", "source", "matrix", "features", "teacher", "executed_source", "executed_input", "normal", "actual", "output"}
            and request["schema"] == "hepta.two-stage-head-independent-audit.request.v1", "request")
    require(request["source"]["path"] == str(Path(__file__).resolve()), "source_path")
    read(request["source"])
    raw = {k: read(request[k]) for k in ("matrix", "features", "teacher", "executed_source", "executed_input", "normal")}
    require(hashlib.sha256(raw["matrix"]).hexdigest() == MATRIX_SHA and hashlib.sha256(raw["features"]).hexdigest() == FEATURE_SHA, "original_identities")
    require(hashlib.sha256(raw["teacher"]).hexdigest() == "61ea66e472aa550c8c248d45a11388f5210e92c597e2fe1a5f89ba95ac4a7371", "teacher_identity")
    names = {"ADMISSION.json", "POLYNOMIALS.json", "NUMERICAL.json", "CANDIDATES.json", "RESULT.json", "RECEIPT.json", "MANIFEST.json"}
    require(set(request["actual"]) == names, "seven_originals")
    actual = {name: read(request["actual"][name]) for name in sorted(names)}
    data = {name: decode(content) for name, content in actual.items()}
    manifest = data["MANIFEST.json"]
    require(manifest["manifest_excludes_itself"] is True and len(manifest["files"]) == 6 and {v["name"] for v in manifest["files"]} == names - {"MANIFEST.json"}, "manifest_namespace")
    for member in manifest["files"]:
        content = actual[member["name"]]
        require(member["bytes"] == len(content) and member["sha256"] == hashlib.sha256(content).hexdigest(), "manifest_member")
        require(member["git_blob"] == hashlib.sha1(b"blob " + str(len(content)).encode() + b"\0" + content).hexdigest(), "manifest_git")
    admission, receipt, result = [data[name] for name in ("ADMISSION.json", "RECEIPT.json", "RESULT.json")]
    original_request = decode(raw["executed_input"])
    require(original_request["source"] == request["executed_source"] and all(original_request[k] == request[k] for k in ("matrix", "features", "teacher")), "source_input_binding")
    require(admission["input_pins"] == receipt["input_pins"] and all(request[k] in admission["input_pins"] for k in ("executed_source", "matrix", "features", "teacher")), "admission_pins")
    normal = decode(raw["normal"])
    terminal = decode(normal["terminal"]["output"])
    require(normal["terminal"]["exit_code"] == 0 and terminal["exit_code"] == terminal["primary"]["exit_code"] == 0 and terminal["publication_complete"] is True, "normal_complete0")
    require(terminal["files"] == 7 and terminal["bytes"] == sum(len(v) for v in actual.values()), "normal_originals")
    command = admission["runtime"]["executable"] + " -I -B -u " + request["executed_source"]["path"] + " < " + request["executed_input"]["path"]
    require(normal["request"]["cmd"] == command, "normal_argv")
    require(receipt["complete"] is True and receipt["input_before_after_verified"] is True and result["exit_code"] == 0, "actual_receipt")
    require(receipt["status"] == result["status"] == terminal["status"] == "BOUNDED_TWO_STAGE_HEAD_MENU_COMPLETE", "actual_status")
    require(receipt["counts"] == result["counts"] == terminal["primary"]["counts"], "actual_counts_match")
    matrix, features, teacher = [decode(raw[k]) for k in ("matrix", "features", "teacher")]
    require((len(matrix["variables"]), len(matrix["E"]), len(matrix["F"]), len(matrix["A"])) == (360, 232, 1832, 24), "original_matrix")
    require(len(features["nodes"]) == 72, "72_nodes")
    for node in features["nodes"]:
        words = struct.unpack("<22I", bytes.fromhex(node["feature_f32_hex"]))
        require(all(((w >> 23) & 255) != 255 for w in words), "finite_actual_features")
        require(words[16:18] == ((0x3f800000, 0) if node["node"] == 0 else (0x3f000000, 0x3f000000)) and words[-4:] == (0x3f800000,) * 4, "actual_remaining_and_mask")
    E, G, A = [[parse_row(row) for row in matrix[key]] for key in ("E", "F", "A")]
    quality = [(r, parsed) for r, parsed in zip(matrix["F"], G) if r["kind"] == "quality"]
    require([(r["context"], r["modality"]) for r, _ in quality] == [(c, m) for c in range(8) for m in range(4)], "32_ordered_floor_rows")
    d = vector(matrix["layers"]["binary64_margin_counterpart"], 24, 512)
    polynomials = data["POLYNOMIALS.json"]
    monomials = [[]] + [[i] for i in range(8)] + [[i, j] for i in range(4) for j in range(4, 8)]
    require(polynomials["monomials"] == monomials and polynomials["d"] == pairs(d), "25_monomials_and_margin")
    require(polynomials["raw_quality_margin_coefficients"] == [pairs(direct_coefficients(c, rhs)) for _, (c, rhs) in quality], "independent_32_coefficient_expansions")
    require(polynomials["normalized_margin_coefficients"] == [pairs(direct_coefficients(c, rhs)) for c, rhs in A], "independent_24_coefficient_expansions")
    teacher_u = vector(teacher["primal"]["occupancy"], 360, 512)
    mean_root = [times(F(1, 8), sumq(teacher_u[45 * c + b] for c in range(8))) for b in range(5)]
    child_sums = [sumq(teacher_u[45 * c + 5 * n + b] for c in range(8) for n in range(1, 9)) for b in range(5)]
    child_mass = sumq(child_sums)
    require(child_mass > 0, "teacher_child_mass")
    mean_child = [bounded(v / child_mass) for v in child_sums]
    starts = [([F(1, 5)] * 5, [F(1, 5)] * 5), ([F(n, 16) for n in [3, 2, 2, 3, 6]], [F(n, 16) for n in [3, 2, 2, 3, 6]]), (mean_root, mean_child)]
    records = data["CANDIDATES.json"]["records"]
    numerical = data["NUMERICAL.json"]["records"]
    require(len(records) == 6 and len(numerical) == 3, "complete_fixed_menu")
    for number, n in enumerate(numerical):
        require(n["entered"] is True and n["returned"] is True and n["candidate_index"] == 3 + number and len(n["x"]) == 9, "returned_proposal")
        root = [F.from_float(v) for v in n["x"][:4]]
        child = [F.from_float(v) for v in n["x"][4:8]]
        root.append(1 - sum(root)); child.append(1 - sum(child))
        starts.append((root, child))
        require(n["fun"] == -n["x"][8] and n["nit"] <= 80, "saved_objective_and_iteration_cap")
    require(sum(len(n["trace"]) for n in numerical) == receipt["counts"]["iteration_callbacks"], "callback_count")
    require(receipt["counts"]["SLSQP_entered"] == receipt["counts"]["SLSQP_returned"] == 3 and receipt["counts"]["exact_candidates"] == 6, "three_calls_six_records")
    summaries = []
    for index, (record, start) in enumerate(zip(records, starts)):
        raw_root, raw_child = start
        require(record["raw_root_q"] == pairs(raw_root) and record["raw_child_q"] == pairs(raw_child), "raw_proposal_binding")
        root, fr = exact_repair(raw_root)
        child, fc = exact_repair(raw_child)
        require(record["root_q"] == pairs(root) and record["child_q"] == pairs(child) and record["p15_uniform_ray_factors"] == [pair(fr), pair(fc)], "exact_repaired_probabilities")
        for name, q in (("root", root), ("child", child)):
            p = [bounded((16 * value - 1) / 11) for value in q]
            require(sumq(q) == sumq(p) == 1 and all(value > 0 for value in p) and max(p) <= 15 * min(p), "P15_domain")
            require(record[name + "_p"] == pairs(p), "p_q_binding")
        u = []
        for context in range(8):
            u.extend(root)
            for first_action in range(4):
                for sign in range(2):
                    u.extend(times(F(1, 2), times(root[first_action], child[b])) for b in range(5))
        require(record["occupancy"] == pairs(u), "full_360_occupancy")
        require(all(dot(c, u) == rhs for c, rhs in E), "all_232_flow_alias")
        all_g = [minus(dot(c, u), rhs) for c, rhs in G]
        require(all(v >= 0 for row, v in zip(matrix["F"], all_g) if row["kind"] != "quality"), "all_nonquality_rows")
        margins = [minus(dot(c, u), rhs) for _, (c, rhs) in quality]
        normalized = [minus(dot(c, u), rhs) for c, rhs in A]
        for j, row in enumerate(matrix["A"]):
            require(times(normalized[j], rational(row["scale"])) == margins[4 * row["context"] + row["modality"]], "exact_scale_identity")
            require(times(d[j], rational(row["scale"])) == rational(matrix["binary64_margin"]), "delta_scale")
        residual = [minus(value, threshold) for value, threshold in zip(normalized, d)]
        tau = min(residual)
        require(record["all_32_original_quality_margins"] == pairs(margins) and record["all_24_normalized_margins"] == pairs(normalized)
                and record["binary64_margin_layer_residuals"] == pairs(residual) and record["tau"] == pair(tau), "all_saved_quality_rows")
        require(record["original_floor_feasible"] == all(v >= 0 for v in margins) and record["exact_binary64_margin_feasible"] == all(v >= 0 for v in residual)
                and record["minimum_F_slack"] == pair(min(all_g)), "exact_candidate_flags")
        require(record["actual_F32_weights_or_Torch_law"] is None and record["actual_float_margin_error_bound"] is None, "not_F32")
        summaries.append({"index": index, "name": record["name"], "root_q": pairs(root), "child_q": pairs(child), "quality_margins": pairs(margins),
                          "tau": pair(tau), "original_floor_feasible": all(v >= 0 for v in margins), "exact_binary64_margin_feasible": all(v >= 0 for v in residual)})
    best = max(range(6), key=lambda j: rational(summaries[j]["tau"]))
    conclusion = result["result"]
    require(best == conclusion["best_exact_tau_index"] == 3, "selected_index3")
    require(conclusion["original_floor_feasible_indices"] == [r["index"] for r in summaries if r["original_floor_feasible"]]
            and conclusion["exact_binary64_margin_feasible_indices"] == [r["index"] for r in summaries if r["exact_binary64_margin_feasible"]], "feasible_index_sets")
    require(conclusion["infeasibility_or_global_optimum"] is None and conclusion["actual_F32_or_deployed_policy"] is None and conclusion["actual_float_gate"] is None, "scope")
    require(F(103, 3) == 1 + 4 + 8 + F(32, 3) + F(32, 3)
            and F(720653, 46875) == 1 + F(14, 5) + F(98, 25) + F(1372, 375) + F(4802, 1875) + F(67228, 46875)
            and (F(103, 3) - 1) / (F(103, 3) + 1) == F(50, 53)
            and F(720653, 46875) > 15 and F(14, 5) < 3 * F(50, 53), "rational_box4_sufficient_bounds")
    require(summaries[3]["original_floor_feasible"] and summaries[3]["exact_binary64_margin_feasible"], "selected_witness_32floors")
    return {"schema": "hepta.two-stage-head-independent-audit.report.v1", "candidates": summaries, "selected_index": 3,
            "P15_implies_real_R_C_each_abs_less_than_2": True, "W16_R_minus_C_W17_opposite_b_C_box4": True,
            "saved_iteration_callbacks": receipt["counts"]["iteration_callbacks"], "saved_nit_sum": sum(n["nit"] for n in numerical),
            "the_two_iteration_numbers_need_not_be_equal": True, "actual_resources_record": receipt["runtime"],
            "actual_CPU_seconds": receipt["CPU_seconds"], "actual_wall_seconds": receipt["wall_seconds"],
            "F32_realization": None, "NDU_improvement": None, "new_solver_model_exp_log_calls": 0}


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
        status, exit_code = "SAVED_TWO_STAGE_HEAD_WITNESSES_VERIFIED", 0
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
        publish(directory, "FINAL.json", {"schema": "hepta.two-stage-head-independent-audit.final.v1", **primary,
                  "passed": exit_code == 0, "CPU_seconds": time.process_time(), "wall_seconds": time.monotonic() - START,
                  "solver_source_imports": 0, "solver_model_exp_log_rank_calls": 0,
                  "fraction_counter_scope": "explicit checked arithmetic wrappers only", "cgroup_enforced": False,
                  "normal_exit0_and_full_manifest_required": True})
        publish(directory, "MANIFEST.json", {"schema": "hepta.two-stage-head-independent-audit.manifest.v1", "files": list(FILES), "manifest_excludes_itself": True})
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
