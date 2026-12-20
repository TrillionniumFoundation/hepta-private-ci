"""Remaining-dependent shared head: bounded proposals and exact saved-law checks."""
import hashlib
import importlib.metadata
import json
import math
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
MATRIX_SHA = "2e1cb8291c3f1f41fc80e581801d106eca3645c997f2d63ad281a408bdf01a79"
FEATURE_SHA = "a8b54b61cb1f46234b41c2bd147f884aead4e43347a6b59d6fac46b077464fb6"
TEACHER_SHA = "61ea66e472aa550c8c248d45a11388f5210e92c597e2fe1a5f89ba95ac4a7371"
THREAD_KEYS = ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "BLIS_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "NUMEXPR_NUM_THREADS")
COUNTS = {"checks": 0, "fraction_operations": 0, "SLSQP_entered": 0, "SLSQP_returned": 0,
          "objective_calls": 0, "constraint_calls": 0, "iteration_callbacks": 0, "exact_candidates": 0}
PINS, FILES, CANDIDATES, NUMERICAL = [], [], [], []
UNSEALED = False
MONOMIALS = [()] + [(i,) for i in range(8)] + [(i, j) for i in range(4) for j in range(4, 8)]
MONOMIAL_INDEX = {m: i for i, m in enumerate(MONOMIALS)}


class Invalid(Exception):
    pass


class Limited(Exception):
    pass


def require(ok, label):
    COUNTS["checks"] += 1
    if not ok:
        raise Invalid(label)


def clock(sealing=False):
    if time.process_time() > (28 if sealing else 25) or time.monotonic() - START > (43 if sealing else 40):
        raise Limited("time")
    if COUNTS["fraction_operations"] > 750000 or COUNTS["constraint_calls"] > 1600 or COUNTS["objective_calls"] > 1200 or COUNTS["iteration_callbacks"] > 240:
        raise Limited("work_cap")


def bound(v, bits=4096):
    if max(abs(v.numerator).bit_length(), v.denominator.bit_length()) > bits:
        raise Limited("fraction_bits")
    return v


def tick(name, cap):
    clock()
    if COUNTS[name] >= cap:
        raise Limited(name + "_cap")
    COUNTS[name] += 1


def add(a, b):
    tick("fraction_operations", 750000)
    bound(a); bound(b)
    n, d = a.numerator * b.denominator + b.numerator * a.denominator, a.denominator * b.denominator
    if max(abs(n).bit_length(), d.bit_length()) > 8192:
        raise Limited("temporary_bits")
    return bound(F(n, d))


def mul(a, b):
    tick("fraction_operations", 750000)
    bound(a); bound(b)
    n, d = a.numerator * b.numerator, a.denominator * b.denominator
    if max(abs(n).bit_length(), d.bit_length()) > 8192:
        raise Limited("temporary_bits")
    return bound(F(n, d))


def total(values):
    out = F(0)
    for value in values:
        out = add(out, value)
    return out


def frac(raw, bits=512):
    require(type(raw) is list and len(raw) == 2 and all(type(v) is str and len(v) <= 1236 for v in raw), "fraction_shape")
    n, d = map(int, raw)
    require(d > 0 and str(n) == raw[0] and str(d) == raw[1], "fraction_tokens")
    value = bound(F(n, d), bits)
    require(value.numerator == n and value.denominator == d, "fraction_reduced")
    return value


def pair(value):
    return [str(value.numerator), str(value.denominator)]


def pairs(values):
    return [pair(value) for value in values]


def canonical(obj):
    return (json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()


def decode(raw):
    return json.loads(raw, parse_constant=lambda value: (_ for _ in ()).throw(Invalid("nonfinite_json")))


def read_pin(pin):
    require(type(pin) is dict and set(pin) == {"path", "bytes", "sha256"} and type(pin["bytes"]) is int and 0 <= pin["bytes"] <= 1048576, "pin")
    path = Path(pin["path"])
    before = path.lstat()
    require(path.is_absolute() and stat.S_ISREG(before.st_mode) and before.st_size == pin["bytes"], "regular_input")
    with path.open("rb") as f:
        raw = f.read(pin["bytes"] + 1)
    after = path.lstat()
    require((before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns) == (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns), "stable_input")
    require(len(raw) == pin["bytes"] and hashlib.sha256(raw).hexdigest() == pin["sha256"], "input_identity")
    PINS.append(pin)
    return raw


def row(raw):
    terms = {}
    for j, n, d in raw["terms"]:
        require(type(j) is int and 0 <= j < 360 and j not in terms, "row_index")
        terms[j] = frac([n, d])
    require(list(terms) == sorted(terms), "ordered_row")
    return terms, frac(raw["rhs"])


def dot(coefficients, vector):
    return total(mul(value, vector[j]) for j, value in coefficients.items())


def occupancy(q_root, q_child):
    require(len(q_root) == len(q_child) == 5 and total(q_root) == total(q_child) == 1 and all(v > 0 for v in q_root + q_child), "two_probability_simplexes")
    one = list(q_root)
    for n in range(1, 9):
        a = (n - 1) // 2
        one.extend(mul(F(1, 2), mul(q_root[a], q_child[b])) for b in range(5))
    require(len(one) == 45, "occupancy_length")
    return one * 8

def linear_forms():
    root = [{(i,): F(1)} for i in range(4)] + [{(): F(1), **{(i,): F(-1) for i in range(4)}}]
    child = [{(i,): F(1)} for i in range(4, 8)] + [{(): F(1), **{(i,): F(-1) for i in range(4, 8)}}]
    return root, child

def occupancy_polynomial(index, forms):
    _, local = divmod(index, 45)
    node, action = divmod(local, 5)
    root, child = forms
    if node == 0:
        return root[action]
    first_action = (node - 1) // 2
    poly = {}
    for a, va in root[first_action].items():
        for b, vb in child[action].items():
            monomial = tuple(sorted(a + b))
            poly[monomial] = add(poly.get(monomial, F(0)), mul(F(1, 2), mul(va, vb)))
    return poly

def polynomial(coefficients, rhs, forms):
    poly = {(): -rhs}
    for j, coefficient in coefficients.items():
        for monomial, value in occupancy_polynomial(j, forms).items():
            poly[monomial] = add(poly.get(monomial, F(0)), mul(coefficient, value))
    require(all(m in MONOMIAL_INDEX for m in poly), "degree_at_most_two")
    return [poly.get(m, F(0)) for m in MONOMIALS]


def evaluate_polynomial(coefficients, x):
    values = []
    for coefficient, monomial in zip(coefficients, MONOMIALS):
        value = coefficient
        for j in monomial:
            value = mul(value, x[j])
        values.append(value)
    return total(values)


def p15_slacks(q):
    return [add(add(mul(F(240), q[j]), -mul(F(16), q[i])), F(-14)) for i in range(5) for j in range(5) if i != j]

def into_p15(q):
    require(len(q) == 5 and total(q) == 1, "proposal_normalization")
    uniform = [F(1, 5)] * 5
    g0, g1 = p15_slacks(uniform), p15_slacks(q)
    t = F(1)
    for a, b in zip(g0, g1):
        if b < 0:
            t = min(t, bound(a / (a - b)))
    if t < 1:
        t = mul(t, F((1 << 40) - 1, 1 << 40))
    repaired = [add(a, mul(t, b - a)) for a, b in zip(uniform, q)]
    require(total(repaired) == 1 and all(v >= 0 for v in p15_slacks(repaired)), "p15_repair")
    p = [bound((16 * v - 1) / 11, 512) for v in repaired]
    require(total(p) == 1 and all(v > 0 for v in p) and max(p) <= 15 * min(p), "p15_probability_domain")
    return [bound(v, 512) for v in repaired], t


def prepare(request):
    require(set(request) == {"schema", "source", "matrix", "features", "teacher", "output"} and request["schema"] == "hepta.two-stage-head-search.request.v1", "request_schema")
    require(request["source"]["path"] == str(Path(__file__).resolve()), "source_path")
    read_pin(request["source"])
    raw = {key: read_pin(request[key]) for key in ("matrix", "features", "teacher")}
    require(hashlib.sha256(raw["matrix"]).hexdigest() == MATRIX_SHA and hashlib.sha256(raw["features"]).hexdigest() == FEATURE_SHA and hashlib.sha256(raw["teacher"]).hexdigest() == TEACHER_SHA, "fixed_inputs")
    matrix, features, teacher = [decode(raw[key]) for key in ("matrix", "features", "teacher")]
    require((len(matrix["variables"]), len(matrix["E"]), len(matrix["F"]), len(matrix["A"])) == (360, 232, 1832, 24), "matrix_shape")
    require(len(features["nodes"]) == 72, "72_saved_nodes")
    for node in features["nodes"]:
        words = struct.unpack("<22I", bytes.fromhex(node["feature_f32_hex"]))
        require(words[-4:] == (0x3f800000,) * 4 and len(node["counts"]) == 5, "five_actions_available")
        require(words[16:18] == ((0x3f800000, 0) if node["node"] == 0 else (0x3f000000, 0x3f000000)), "two_actual_remaining_stages")
    common = [3, 2, 2, 3, 6]
    require(sum(node["counts"] == common for node in features["nodes"]) == 71, "common_saved_table_seed_scope")
    exceptional = [node for node in features["nodes"] if node["counts"] != common]
    require(len(exceptional) == 1 and exceptional[0]["context"] == 3 and exceptional[0]["node"] == 0 and exceptional[0]["counts"] == [3, 2, 3, 2, 6], "exceptional_root_not_same_baseline")
    E, G, A = [[row(r) for r in matrix[key]] for key in ("E", "F", "A")]
    d = [frac(v) for v in matrix["layers"]["binary64_margin_counterpart"]]
    require(len(d) == 24 and all(0 <= value <= 1 for value in d), "fixed_margin_domain")
    require([(r["context"], r["modality"]) for r in matrix["A"]] == [(c, m) for c in range(8) for m in (1, 2, 3)], "24_normalized_rows")
    forms = linear_forms()
    quality = [(raw_row, parsed) for raw_row, parsed in zip(matrix["F"], G) if raw_row["kind"] == "quality"]
    require(len(quality) == 32 and [(r["context"], r["modality"]) for r, _ in quality] == [(c, m) for c in range(8) for m in range(4)], "32_original_rows")
    qpolys = [polynomial(coeff, rhs, forms) for _, (coeff, rhs) in quality]
    apolys = [polynomial(coeff, rhs, forms) for coeff, rhs in A]
    require(all(all(value == 0 for value in qpolys[c * 4]) for c in range(8)), "eight_exact_constant_text_margins")
    teacher_u = [frac(v) for v in teacher["primal"]["occupancy"]]
    require(len(teacher_u) == 360 and teacher["coupled_matrix_sha256"] == "1c751665ae30551104d09c1c29c5354f5a1de77b310c45a56adff5a3b7d4f8b7", "teacher_proposal_identity")
    average_root = [mul(F(1, 8), total(teacher_u[45 * c + j] for c in range(8))) for j in range(5)]
    child_sums = [total(teacher_u[45 * c + 5 * n + j] for c in range(8) for n in range(1, 9)) for j in range(5)]
    child_mass = total(child_sums)
    require(child_mass > 0, "positive_teacher_child_reach")
    average_child = [bound(v / child_mass, 512) for v in child_sums]
    seeds = [("uniform", [F(1, 5)] * 5, [F(1, 5)] * 5),
             ("common_saved_node_table_not_full_baseline", [F(v, 16) for v in common], [F(v, 16) for v in common]),
             ("coupled_root_and_reach_weighted_child_average", average_root, average_child)]
    return {"matrix": matrix, "E": E, "F": G, "A": A, "d": d, "quality": quality, "quality_polys": qpolys, "A_polys": apolys, "seeds": seeds}


def exact_candidate(problem, name, raw_root, raw_child):
    require(COUNTS["exact_candidates"] < 6, "six_candidate_cap")
    q_root, repair_root = into_p15(raw_root)
    q_child, repair_child = into_p15(raw_child)
    u = occupancy(q_root, q_child)
    x = q_root[:4] + q_child[:4]
    er = [add(dot(c, u), -rhs) for c, rhs in problem["E"]]
    gs = [add(dot(c, u), -rhs) for c, rhs in problem["F"]]
    av = [add(dot(c, u), -rhs) for c, rhs in problem["A"]]
    require(all(v == 0 for v in er) and all(v >= 0 for r, v in zip(problem["matrix"]["F"], gs) if r["kind"] != "quality"), "structural_occupancy_constraints")
    margins = [add(dot(c, u), -rhs) for _, (c, rhs) in problem["quality"]]
    require(margins == [evaluate_polynomial(poly, x) for poly in problem["quality_polys"]], "direct_32_rows_equal_polynomials")
    require(av == [evaluate_polynomial(poly, x) for poly in problem["A_polys"]], "direct_24_rows_equal_polynomials")
    for j, r in enumerate(problem["matrix"]["A"]):
        require(mul(av[j], frac(r["scale"])) == margins[4 * r["context"] + r["modality"]], "normalization_exact")
        require(mul(problem["d"][j], frac(r["scale"])) == frac(problem["matrix"]["binary64_margin"]), "margin_layer_exact")
    residuals = [add(v, -d) for v, d in zip(av, problem["d"])]
    p_root = [(16 * v - 1) / 11 for v in q_root]
    p_child = [(16 * v - 1) / 11 for v in q_child]
    result = {"name": name, "raw_root_q": pairs(raw_root), "raw_child_q": pairs(raw_child),
              "p15_uniform_ray_factors": [pair(repair_root), pair(repair_child)], "root_q": pairs(q_root), "child_q": pairs(q_child),
              "root_p": pairs(p_root), "child_p": pairs(p_child), "occupancy": pairs(u),
              "all_232_E_zero": True, "all_1800_nonquality_F_nonnegative": True,
              "all_32_original_quality_margins": pairs(margins), "all_24_normalized_margins": pairs(av),
              "binary64_margin_layer_residuals": pairs(residuals), "tau": pair(min(residuals)),
              "original_floor_feasible": all(v >= 0 for v in margins), "exact_binary64_margin_feasible": all(v >= 0 for v in residuals),
              "minimum_F_slack": pair(min(gs)), "box4_remaining_head_exists_in_exact_reals": True,
              "actual_F32_weights_or_Torch_law": None, "actual_float_margin_error_bound": None}
    CANDIDATES.append(result)
    COUNTS["exact_candidates"] += 1
    return q_root, q_child, min(residuals)

def float_polynomials(coefficients, x):
    values, gradients = [], []
    for poly in coefficients:
        value, grad = 0.0, [0.0] * 8
        for coefficient, monomial in zip(poly, MONOMIALS):
            term = coefficient
            for j in monomial:
                term *= x[j]
            value += term
            for position, j in enumerate(monomial):
                derivative = coefficient
                for k, coordinate in enumerate(monomial):
                    if k != position:
                        derivative *= x[coordinate]
                grad[j] += derivative
        values.append(value); gradients.append(grad)
    return values, gradients


def numerical_search(problem, prepared_seeds, np, minimize):
    coefficients = [[float(v) for v in poly] for poly in problem["A_polys"]]
    deltas = [float(v) for v in problem["d"]]
    require(all(math.isfinite(v) for poly in coefficients for v in poly) and all(math.isfinite(v) for v in deltas), "finite_fixed_polynomial_coefficients")
    derivative_q = [[float(i == j) for j in range(4)] for i in range(4)] + [[-1.0] * 4]
    ratio_grad = []
    for stage in range(2):
        for i in range(5):
            for j in range(5):
                if i != j:
                    g = [0.0] * 9
                    for k in range(4):
                        g[4 * stage + k] = 240.0 * derivative_q[j][k] - 16.0 * derivative_q[i][k]
                    ratio_grad.append(g)

    def finite_vector(z):
        clock()
        values = [float(v) for v in z]
        if len(values) != 9 or not all(math.isfinite(v) for v in values):
            raise Limited("nonfinite_numeric_iterate")
        return values

    def objective(z):
        tick("objective_calls", 1200)
        return -finite_vector(z)[8]

    def objective_jac(z):
        finite_vector(z)
        return np.array([0.0] * 8 + [-1.0])

    def constraints(z):
        tick("constraint_calls", 1600)
        x = finite_vector(z)
        values, _ = float_polynomials(coefficients, x[:8])
        stages = [x[:4] + [1.0 - sum(x[:4])], x[4:8] + [1.0 - sum(x[4:8])]]
        return np.array([v - d - x[8] for v, d in zip(values, deltas)] +
                        [240.0 * q[j] - 16.0 * q[i] - 14.0 for q in stages for i in range(5) for j in range(5) if i != j])

    def constraint_jac(z):
        tick("constraint_calls", 1600)
        x = finite_vector(z)
        _, gradients = float_polynomials(coefficients, x[:8])
        return np.array([g + [-1.0] for g in gradients] + ratio_grad)

    for name, q_root, q_child, tau in prepared_seeds:
        clock()
        require(COUNTS["SLSQP_entered"] < 3, "three_SLSQP_cap")
        record = {"seed": name, "entered": True, "returned": False, "trace": [], "candidate_index": None}
        NUMERICAL.append(record)
        initial = [float(v) for v in q_root[:4] + q_child[:4]] + [max(-2.0, min(2.0, float(tau) - 1e-8))]

        def callback(z):
            tick("iteration_callbacks", 240)
            values = finite_vector(z)
            record["trace"].append(values)

        COUNTS["SLSQP_entered"] += 1
        returned = minimize(objective, np.array(initial), method="SLSQP", jac=objective_jac,
                            bounds=[(9.0 / 122.0, 23.0 / 38.0)] * 8 + [(-2.0, 2.0)],
                            constraints={"type": "ineq", "fun": constraints, "jac": constraint_jac},
                            callback=callback, options={"maxiter": 80, "ftol": 1e-12, "disp": False})
        COUNTS["SLSQP_returned"] += 1
        x = finite_vector(returned.x)
        require(math.isfinite(float(returned.fun)) and float(returned.fun) == -x[8], "returned_objective_identity")
        record.update({"returned": True, "success_flag": bool(returned.success), "status": int(returned.status),
                       "message": str(returned.message)[:512], "nit": int(returned.nit), "nfev": int(returned.nfev),
                       "njev": int(returned.njev), "x": x, "fun": float(returned.fun)})
        require(record["nit"] <= 80, "iteration_bound")
        raw_root = [bound(F.from_float(v), 512) for v in x[:4]]
        raw_child = [bound(F.from_float(v), 512) for v in x[4:8]]
        raw_root.append(add(F(1), -total(raw_root)))
        raw_child.append(add(F(1), -total(raw_child)))
        exact_candidate(problem, name + ":returned", raw_root, raw_child)
        record["candidate_index"] = len(CANDIDATES) - 1

def execute(request, directory, runtime):
    problem = prepare(request)
    require(sum(p["bytes"] for p in PINS) <= 1048576, "joint_input_cap")
    publish(directory, "ADMISSION.json", {"schema": "hepta.two-stage-head-search.admission.v1", "input_pins": list(PINS), "runtime": runtime,
            "subclass": "one shared root q and one shared child q; remaining-dependent exact-real box4 head", "original_kappa_unchanged": True,
            "fixed_starts": [seed[0] for seed in problem["seeds"]], "finite_search_failure_is_not_infeasibility": True})
    publish(directory, "POLYNOMIALS.json", {"schema": "hepta.two-stage-head-search.polynomials.v1", "monomials": [list(m) for m in MONOMIALS],
            "raw_quality_margin_coefficients": [pairs(p) for p in problem["quality_polys"]], "normalized_margin_coefficients": [pairs(p) for p in problem["A_polys"]],
            "d": pairs(problem["d"]), "root_occupancy": "root_q_b", "child_occupancy": "root_q_a*child_q_b/2", "parameter_coordinates": "root_q0..3,child_q0..3; each q4=1-sum(own first4)",
            "bias_construction": "per stage ell=centered log((16q-1)/11); R,C=atanh(ell/1.5); W16=R-C; W17=-(R-C); b=C; all other W=0",
            "bias_expression_evaluated": False})
    seeds = [(name, *exact_candidate(problem, name + ":seed", qr, qc)) for name, qr, qc in problem["seeds"]]
    require(importlib.metadata.version("numpy") == "2.3.5" and importlib.metadata.version("scipy") == "1.17.0", "frozen_packages")
    import numpy as np
    from scipy.optimize import minimize
    numerical_search(problem, seeds, np, minimize)
    require(COUNTS["SLSQP_entered"] == COUNTS["SLSQP_returned"] == 3 and COUNTS["exact_candidates"] == 6, "complete_fixed_menu")
    return {"schema": "hepta.two-stage-head-search.result.v1", "best_exact_tau_index": max(range(len(CANDIDATES)), key=lambda j: frac(CANDIDATES[j]["tau"], 4096)),
            "original_floor_feasible_indices": [j for j, c in enumerate(CANDIDATES) if c["original_floor_feasible"]],
            "exact_binary64_margin_feasible_indices": [j for j, c in enumerate(CANDIDATES) if c["exact_binary64_margin_feasible"]],
            "infeasibility_or_global_optimum": None, "shared115_exact_real_two_stage_subclass": True,
            "actual_F32_or_deployed_policy": None, "actual_float_gate": None, "new_neural_or_saved_tree_forward_backward_calls": 0,
            "new_exp_log_atanh_rank_LP_DP_calls": 0, "SLSQP_proposal_calls": 3, "kappa_or_generator_modified": False}


def publish(directory, name, obj):
    global UNSEALED
    clock(sealing=True)
    require(not UNSEALED and len(FILES) < 7, "publication_slot")
    raw = canonical(obj)
    if len(raw) > 1048576 or sum(item["bytes"] for item in FILES) + len(raw) > 4194304:
        raise Limited("publication_bytes")
    UNSEALED = True
    with (directory / name).open("xb") as f:
        require(f.write(raw) == len(raw), "complete_output_write")
        f.flush(); os.fsync(f.fileno())
    require((directory / name).read_bytes() == raw, "output_readback")
    FILES.append({"name": name, "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
                  "git_blob": hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()})
    UNSEALED = False


def limits():
    require(sys.platform == "linux" and sys.implementation.name == "cpython" and sys.version_info[:3] == (3, 12, 16) and sys.flags.isolated and sys.dont_write_bytecode, "frozen_python")
    effective = {}
    for label, kind, soft, hard in (("CPU", resource.RLIMIT_CPU, 30, 31), ("AS", resource.RLIMIT_AS, 536870912, 536870912),
                                    ("FSIZE", resource.RLIMIT_FSIZE, 1048576, 1048576), ("NOFILE", resource.RLIMIT_NOFILE, 64, 64)):
        old = resource.getrlimit(kind)
        hard = hard if old[1] == resource.RLIM_INFINITY else min(hard, old[1])
        soft = min(soft, hard) if old[0] == resource.RLIM_INFINITY else min(soft, hard, old[0])
        resource.setrlimit(kind, (soft, hard))
        effective[label] = {"inherited": list(old), "effective": list(resource.getrlimit(kind))}
    affinity = os.sched_getaffinity(0)
    require(bool(affinity), "nonempty_affinity")
    os.sched_setaffinity(0, {min(affinity)})
    nice = os.getpriority(os.PRIO_PROCESS, 0)
    if nice < 15:
        os.nice(15 - nice)
    old_thread_env = {key: os.environ.get(key) for key in THREAD_KEYS}
    for key in THREAD_KEYS:
        os.environ[key] = "1"
    signal.signal(signal.SIGALRM, signal.SIG_DFL)
    signal.alarm(45)
    return {"python": sys.version, "executable": sys.executable, "numpy": importlib.metadata.version("numpy"),
            "scipy": importlib.metadata.version("scipy"), "limits": effective, "affinity_effective": sorted(os.sched_getaffinity(0)),
            "nice": os.getpriority(os.PRIO_PROCESS, 0), "thread_environment_before": old_thread_env,
            "thread_environment_effective": {key: os.environ[key] for key in THREAD_KEYS},
            "cgroup": False, "external_watchdog": False, "alarm_seconds": 45,
            "work_wall_clock_begins_at_source_module_entry": True, "affinity_is_not_observed_thread_count": True}


def main():
    directory, owned, runtime, result = None, False, None, None
    status, reason, exit_code = "UNKNOWN_PREFIX", None, 1
    postimages = False
    try:
        runtime = limits()
        raw = sys.stdin.buffer.read(16385)
        require(len(raw) <= 16384, "request_bytes")
        request = decode(raw)
        directory = Path(request["output"])
        require(directory.is_absolute() and not directory.exists() and not directory.is_symlink(), "new_output_directory")
        directory.mkdir(mode=0o700)
        owned = True
        result = execute(request, directory, runtime)
        for pin in PINS:
            path = Path(pin["path"])
            st = path.lstat()
            require(stat.S_ISREG(st.st_mode) and st.st_size == pin["bytes"], "input_postimage_stat")
            with path.open("rb") as f:
                saved = f.read(pin["bytes"] + 1)
            require(len(saved) == pin["bytes"] and hashlib.sha256(saved).hexdigest() == pin["sha256"], "input_postimage_sha")
        postimages = True
        status, exit_code = "BOUNDED_TWO_STAGE_HEAD_MENU_COMPLETE", 0
    except Invalid as exc:
        status, reason = "REJECTED_INPUT_OR_EXACT_IDENTITY", str(exc)
    except (Limited, MemoryError) as exc:
        status, reason = "UNKNOWN_RESOURCE_LIMIT", type(exc).__name__ + ":" + str(exc)
    except OSError as exc:
        status, reason = "UNKNOWN_IO", type(exc).__name__ + ":" + str(exc)
    except Exception as exc:
        status, reason = "UNKNOWN_IMPLEMENTATION", type(exc).__name__ + ":" + str(exc)
    primary = {"status": status, "reason": reason, "exit_code": exit_code, "counts": dict(COUNTS)}
    complete = False
    try:
        if not owned or UNSEALED:
            raise Limited("publication_not_sealable")
        publish(directory, "NUMERICAL.json", {"schema": "hepta.two-stage-head-search.numerical.v1", "records": NUMERICAL,
                "method": "SLSQP", "options": {"maxiter": 80, "ftol": 1e-12, "disp": False},
                "analytic_jacobian": True, "numerical_flags_are_not_feasibility_proofs": True})
        publish(directory, "CANDIDATES.json", {"schema": "hepta.two-stage-head-search.candidates.v1", "records": CANDIDATES})
        publish(directory, "RESULT.json", {"schema": "hepta.two-stage-head-search.final-result.v1", **primary, "result": result,
                "normal_exit0_full_seven_required": True, "no_witness_means_infeasibility": False})
        publish(directory, "RECEIPT.json", {"schema": "hepta.two-stage-head-search.receipt.v1", **primary, "complete": exit_code == 0,
                "input_pins": PINS, "input_before_after_verified": postimages, "runtime": runtime,
                "CPU_seconds": time.process_time(), "wall_seconds": time.monotonic() - START,
                "maxrss_bytes_linux": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024,
                "fraction_counter_scope": "explicit add/mul wrappers; not all constructors, divisions or comparisons",
                "model_forward_backward_calls": 0, "exp_log_atanh_rank_LP_DP_calls": 0,
                "no_sampler_or_F32_realization": True, "normal_exit0_full_manifest_required": True})
        publish(directory, "MANIFEST.json", {"schema": "hepta.two-stage-head-search.manifest.v1", "files": list(FILES), "manifest_excludes_itself": True})
        require({p.name for p in directory.iterdir()} == {item["name"] for item in FILES}, "final_namespace")
        require(exit_code != 0 or len(FILES) == 7, "seven_complete_files")
        complete = True
    except Exception as exc:
        status, reason, exit_code = "UNKNOWN_PUBLICATION_PREFIX", type(exc).__name__ + ":" + str(exc), 1
    signal.alarm(0)
    print(json.dumps({"status": status, "reason": reason, "primary": primary, "exit_code": exit_code,
                      "publication_complete": complete, "files": len(FILES), "bytes": sum(item["bytes"] for item in FILES)}, sort_keys=True))
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
