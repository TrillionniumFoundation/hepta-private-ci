"""Eight numerical LP proposals with authoritative exact rational postchecks."""
import hashlib
import importlib.metadata
import json
import math
import os
from pathlib import Path
import platform
import resource
import signal
import stat
import sys
import time
import warnings
from fractions import Fraction as F

START = time.monotonic()
GRID = 1 << 48
D = 3377596642099200000
MATRIX_SHA = "2e1cb8291c3f1f41fc80e581801d106eca3645c997f2d63ad281a408bdf01a79"
SCHEMA = "hepta.continuous-policy-slack-highs.request.v1"
LIMIT_BYTES = 8 * 1024 * 1024
THREAD_ENV = ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "NUMEXPR_NUM_THREADS", "BLIS_NUM_THREADS")
OPTIONS = {"time_limit": 4.0, "maxiter": 10000, "presolve": True, "disp": False,
           "primal_feasibility_tolerance": 1e-9, "dual_feasibility_tolerance": 1e-9,
           "simplex_dual_edge_weight_strategy": "steepest-devex", "threads": 1, "parallel": False}
COUNTS = {"checks": 0, "checked_fraction_operations": 0, "solver_calls_entered": 0,
          "solver_calls_returned": 0, "numerical_records_saved": 0, "root_certificates_saved": 0}
FILES = []
UNSEALED = False
INPUT_PINS = []


class Rejected(Exception):
    pass


class Limited(Exception):
    pass


class MissingNumerical(Exception):
    pass


def need(condition, label):
    COUNTS["checks"] += 1
    if not condition:
        raise Rejected(label)


def work(sealing=False):
    if time.monotonic() - START > (56 if sealing else 50) or time.process_time() > (39 if sealing else 35):
        raise Limited("work_time")
    if COUNTS["checked_fraction_operations"] > 1000000:
        raise Limited("fraction_operation_cap")


def bound(x, bits=4096):
    if max(abs(x.numerator).bit_length(), x.denominator.bit_length()) > bits:
        raise Limited("fraction_bits:" + str(bits))
    return x


def op(a, b, kind):
    COUNTS["checked_fraction_operations"] += 1
    work()
    bound(a)
    bound(b)
    if kind in ("+", "-"):
        pre = max(abs(a.numerator).bit_length() + b.denominator.bit_length(),
                  abs(b.numerator).bit_length() + a.denominator.bit_length()) + 1
        if pre > 8192:
            raise Limited("temporary_integer_prebound")
        n = a.numerator * b.denominator + (1 if kind == "+" else -1) * b.numerator * a.denominator
        d = a.denominator * b.denominator
    elif kind == "*":
        n, d = a.numerator * b.numerator, a.denominator * b.denominator
    else:
        need(kind == "/" and b != 0, "valid_division")
        n, d = a.numerator * b.denominator, a.denominator * b.numerator
    if max(abs(n).bit_length(), abs(d).bit_length()) > 8192:
        raise Limited("temporary_integer_bits")
    return bound(F(n, d))


def add(a, b):
    return op(a, b, "+")


def sub(a, b):
    return op(a, b, "-")


def mul(a, b):
    return op(a, b, "*")


def div(a, b):
    return op(a, b, "/")


def total(values):
    out = F(0)
    for v in values:
        out = add(out, v)
    return out


def q(value):
    need(type(value) is list and len(value) == 2 and all(type(v) is str for v in value), "fraction_pair")
    if any(len(v.lstrip("-")) > 155 for v in value):
        raise Limited("fraction_input_digits")
    n, d = map(int, value)
    need(d > 0 and str(n) == value[0] and str(d) == value[1], "canonical_fraction_tokens")
    out = bound(F(n, d), 512)
    need(out.numerator == n and out.denominator == d, "reduced_fraction")
    return out


def pair(x):
    return [str(x.numerator), str(x.denominator)]


def pairs(values):
    return [pair(v) for v in values]


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()


def parse(raw):
    return json.loads(raw, parse_constant=lambda v: (_ for _ in ()).throw(Rejected("nonfinite_json")))


def read_pin(pin, cap=1048576):
    need(type(pin) is dict and set(pin) == {"path", "bytes", "sha256"}, "pin_fields")
    need(type(pin["bytes"]) is int and 0 <= pin["bytes"] <= cap, "pin_size")
    path = Path(pin["path"])
    need(path.is_absolute(), "absolute_input")
    st = path.lstat()
    need(stat.S_ISREG(st.st_mode) and st.st_size == pin["bytes"], "regular_input")
    with path.open("rb") as f:
        raw = f.read(cap + 1)
    after = path.lstat()
    need((st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns) == (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns), "stable_read")
    need(len(raw) == pin["bytes"] and hashlib.sha256(raw).hexdigest() == pin["sha256"], "input_sha")
    INPUT_PINS.append(dict(pin))
    work()
    return raw


def publish(directory, name, value, cap=1048576, sealing=False):
    global UNSEALED
    work(sealing)
    need(not UNSEALED, "unsealed_prefix")
    raw = canonical(value)
    if len(raw) > cap or sum(p["bytes"] for p in FILES) + len(raw) > LIMIT_BYTES:
        raise Limited("output_bytes")
    UNSEALED = True
    path = directory / name
    with path.open("xb") as f:
        if f.write(raw) != len(raw):
            raise Limited("partial_write")
        f.flush()
        os.fsync(f.fileno())
    need(path.read_bytes() == raw, "output_readback")
    FILES.append({"name": name, "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
                  "git_blob": hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()})
    UNSEALED = False


def sparse(row):
    result = {}
    for index, n, d in row["terms"]:
        need(type(index) is int and 0 <= index < 360 and index not in result, "sparse_index")
        result[index] = q([n, d])
    need(list(result) == sorted(result), "sparse_order")
    return result


def dot(coefficients, vector):
    return total(mul(v, vector[j]) for j, v in coefficients.items())


def split_problem(matrix, baseline, c):
    start = 45 * c
    selected = {}
    for name in ("E", "F", "A"):
        rows = []
        for global_index, raw in enumerate(matrix[name]):
            coeff = sparse(raw)
            belongs = raw.get("context") == c if name == "A" else bool(coeff) and all(start <= j < start + 45 for j in coeff)
            if belongs:
                need(all(start <= j < start + 45 for j in coeff), "root_row_partition")
                rows.append({"index": global_index, "coeff": {j - start: v for j, v in coeff.items()},
                             "rhs": q(raw["rhs"]), "raw": raw})
        selected[name] = rows
    E, G, A = selected["E"], selected["F"], selected["A"]
    need((len(E), len(G), len(A)) == (29, 229, 3), "per_root_matrix_shape")
    flow = [i for i, r in enumerate(E) if r["raw"]["kind"] == "flow"]
    need(len(flow) == 9, "nine_flows")
    root = [i for i in flow if E[i]["rhs"] == 1]
    need(len(root) == 1 and E[root[0]]["coeff"] == {i: F(1) for i in range(5)}, "root_flow")
    children = [i for i in flow if i != root[0]]
    expected = [{(n - 1) // 2: F(-1, 2), **{n * 5 + a: F(1) for a in range(5)}} for n in range(1, 9)]
    need(all(E[i]["rhs"] == 0 and E[i]["coeff"] in expected for i in children), "child_flow_pattern")
    repair, W = [F(0)] * 45, [F(0)] * 45
    for i in flow:
        for j, value in E[i]["coeff"].items():
            W[j] = add(W[j], value)
            repair[j] = add(repair[j], mul(F(2) if i == root[0] else F(1), value))
    need(repair == [F(1)] * 4 + [F(2)] + [F(1)] * 40, "exact_repair_columns")
    need(W == [F(0)] * 4 + [F(1)] * 41, "terminal_mass_flow_identity")
    numeric_F, transforms = [], []
    for i, r in enumerate(G):
        if r["raw"]["kind"] != "quality":
            numeric_F.append({"coeff": r["coeff"], "rhs": r["rhs"]})
            continue
        kappa, m = r["rhs"], r["raw"]["modality"]
        match = [a for a in A if a["raw"]["modality"] == m]
        scale = q(match[0]["raw"]["scale"]) if match else F(1)
        need(scale > 0 and (match or m == 0), "quality_preconditioning_scale")
        centered = {j: div(sub(r["coeff"].get(j, F(0)), mul(kappa, W[j])), scale) for j in range(45)}
        centered = {j: v for j, v in centered.items() if v}
        need(not match or centered == match[0]["coeff"], "centered_quality_equals_A")
        need(bool(match) or not centered, "constant_text_zero_row")
        numeric_F.append({"coeff": centered, "rhs": F(0)})
        transforms.append({"local_F_index": i, "scale": scale, "kappa": kappa})
        need(D % kappa.denominator == 0 and all(D % v.denominator == 0 for v in r["coeff"].values()), "fixed_quality_common_denominator")
        if match:
            b = mul(scale, F(D))
            need(b.denominator == 1 and 1 <= b <= D, "integer_range_numerator")
    need(len(transforms) == 4, "four_original_floor_rows")
    d = [q(matrix["layers"]["binary64_margin_counterpart"][a["index"]]) for a in A]
    return {"context": c, "E": E, "F": G, "A": A, "numeric_F": numeric_F, "quality_transforms": transforms,
            "flow": flow, "root_flow": root[0], "child_flows": children, "d": d,
            "baseline": [q(v) for v in baseline["occupancy"][start:start + 45]]}


def finite_fraction(value):
    if value is None or not math.isfinite(float(value)) or abs(float(value)) > 2**40:
        raise MissingNumerical("finite_bounded_numeric_required")
    return F.from_float(float(value))


def grid(value):
    return F(round(mul(value, F(GRID))), GRID)


def slacks(problem, u):
    e = [sub(dot(r["coeff"], u), r["rhs"]) for r in problem["E"]]
    f = [sub(dot(r["coeff"], u), r["rhs"]) for r in problem["F"]]
    a = [sub(dot(r["coeff"], u), d) for r, d in zip(problem["A"], problem["d"])]
    return e, f, a


def verified_primal(problem, u):
    e, f, a = slacks(problem, u)
    need(all(v >= 0 for v in u) and all(v == 0 for v in e) and all(v >= 0 for v in f), "exact_primal_original_rows")
    tau = min(a)
    for v in u + [tau]:
        bound(v, 512)
    return {"occupancy": pairs(u), "tau": pair(tau), "E_residuals": pairs(e), "F_slacks": pairs(f),
            "normalized_slacks_before_tau": pairs(a), "extra_row_slacks": pairs(sub(v, tau) for v in a)}, tau


def primal_proposal(problem, raw_x):
    base = problem["baseline"]
    base_record, base_tau = verified_primal(problem, base)
    try:
        if raw_x is None or len(raw_x) != 46:
            raise MissingNumerical("missing_primal_vector")
        raw = [finite_fraction(v) for v in raw_x]
    except MissingNumerical as exc:
        return base_record, {"selected": "known_baseline", "reason": str(exc), "mixture_fraction": ["0", "1"]}
    trial = [F(0)] * 45
    for a in range(4):
        trial[a] = grid(raw[a])
    trial[4] = sub(F(1), total(trial[:4]))
    for a0 in range(4):
        n0, n1 = 1 + 2 * a0, 2 + 2 * a0
        child = [grid(div(add(raw[n0 * 5 + a], raw[n1 * 5 + a]), F(2))) for a in range(4)]
        child.append(sub(div(trial[a0], F(2)), total(child)))
        trial[n0 * 5:n0 * 5 + 5] = child
        trial[n1 * 5:n1 * 5 + 5] = child
    e, trial_f, _ = slacks(problem, trial)
    need(all(v == 0 for v in e), "reconstructed_exact_flow_alias")
    _, base_f, _ = slacks(problem, base)
    t = F(1)
    limiting = []
    for i, (b, r) in enumerate(zip(base + base_f, trial + trial_f)):
        need(b >= 0, "baseline_slack_nonnegative")
        if r < 0:
            limit = div(b, sub(b, r))
            if limit < t:
                t, limiting = limit, [i]
            elif limit == t:
                limiting.append(i)
    need(0 <= t <= 1, "segment_fraction")
    mixed = [add(mul(sub(F(1), t), b), mul(t, r)) for b, r in zip(base, trial)]
    mixed_record, mixed_tau = verified_primal(problem, mixed)
    chosen = mixed_record if mixed_tau >= base_tau else base_record
    return chosen, {"selected": "reconstructed_segment" if mixed_tau >= base_tau else "known_baseline",
                    "grid_bits": 48, "mixture_fraction": pair(t), "limiting_rows_nonnegative_then_F": limiting,
                    "trial_occupancy": pairs(trial), "trial_F_slacks": pairs(trial_f),
                    "baseline_tau": pair(base_tau), "segment_tau": pair(mixed_tau),
                    "numerical_solver_tau_not_used_as_proof": float(raw_x[-1]).hex()}


def transpose(rows, weights, width=45):
    out = [F(0)] * width
    for r, weight in zip(rows, weights):
        for j, value in r["coeff"].items():
            out[j] = add(out[j], mul(value, weight))
    return out


def dual_values(problem, y, z, lam):
    ey = transpose(problem["E"], y)
    fz = transpose(problem["F"], z)
    al = transpose(problem["A"], lam)
    w = [sub(sub(e, f), a) for e, f, a in zip(ey, fz, al)]
    by = total(mul(r["rhs"], v) for r, v in zip(problem["E"], y))
    fz_value = total(mul(r["rhs"], v) for r, v in zip(problem["F"], z))
    dl = total(mul(d, v) for d, v in zip(problem["d"], lam))
    return w, sub(sub(by, fz_value), dl), {"b_y": pair(by), "f_z": pair(fz_value), "d_lambda": pair(dl)}


def dual_proposal(problem, raw_eq, raw_ineq):
    try:
        if raw_eq is None or raw_ineq is None or len(raw_eq) != 29 or len(raw_ineq) != 232:
            raise MissingNumerical("missing_dual_vectors")
        y = [-grid(finite_fraction(v)) for v in raw_eq]
        raw_z = [-grid(finite_fraction(v)) for v in raw_ineq[:229]]
        raw_lam = [-grid(finite_fraction(v)) for v in raw_ineq[229:]]
    except MissingNumerical as exc:
        return None, {"reason": str(exc)}
    z, lam = [max(F(0), v) for v in raw_z], [max(F(0), v) for v in raw_lam]
    normalizer = total(lam)
    if normalizer == 0:
        return None, {"reason": "zero_nonnegative_lambda_sum", "negative_z_clipped": sum(v < 0 for v in raw_z)}
    y, z, lam = ([div(v, normalizer) for v in vector] for vector in (y, z, lam))
    normalized_y, normalized_z = list(y), list(z)
    for transform in problem["quality_transforms"]:
        i = transform["local_F_index"]
        z[i] = div(z[i], transform["scale"])
        shift = mul(transform["kappa"], z[i])
        for k in problem["flow"]:
            y[k] = add(y[k], shift)
    before_w, before_B, _ = dual_values(problem, y, z, lam)
    epsilon = max(F(0), -min(before_w))
    y[problem["root_flow"]] = add(y[problem["root_flow"]], mul(F(2), epsilon))
    for k in problem["child_flows"]:
        y[k] = add(y[k], epsilon)
    w, B, components = dual_values(problem, y, z, lam)
    need(all(v >= 0 for v in z + lam + w) and total(lam) == 1, "exact_dual_original_columns")
    need(sub(B, before_B) == mul(F(2), epsilon), "repair_upper_increment")
    need(w == [add(v, mul(epsilon, F(2) if j == 4 else F(1))) for j, v in enumerate(before_w)], "repair_all_columns")
    for v in y + z + lam + [B]:
        bound(v, 512)
    record = {"y": pairs(y), "z": pairs(z), "lambda": pairs(lam), "upper": pair(B),
              "column_slacks": pairs(w), "objective_components": components}
    repair = {"grid_bits": 48, "negative_z_clipped": sum(v < 0 for v in raw_z),
              "negative_lambda_clipped": sum(v < 0 for v in raw_lam), "lambda_sum_before_normalization": pair(normalizer),
              "normalized_numeric_y": pairs(normalized_y), "normalized_numeric_z": pairs(normalized_z),
              "original_columns_before_repair": pairs(before_w), "upper_before_repair": pair(before_B),
              "epsilon": pair(epsilon), "upper_increase": pair(mul(F(2), epsilon)),
              "flow_indices_shifted": problem["flow"], "root_flow_double_shift": problem["root_flow"]}
    return record, repair


def float_hex_vector(values):
    return None if values is None else [float(v).hex() for v in values]


def solver_record(result):
    out = {"success": bool(result.success), "status": int(result.status), "message": str(result.message),
           "nit": int(result.nit), "crossover_nit": int(getattr(result, "crossover_nit", 0)),
           "fun": None if result.fun is None else float(result.fun).hex(), "x": float_hex_vector(result.x),
           "slack": float_hex_vector(getattr(result, "slack", None)), "con": float_hex_vector(getattr(result, "con", None))}
    for name in ("eqlin", "ineqlin", "lower", "upper"):
        field = getattr(result, name, None)
        out[name] = None if field is None else {"residual": float_hex_vector(getattr(field, "residual", None)),
                                               "marginals": float_hex_vector(getattr(field, "marginals", None))}
    return out


def numerical_problem(problem):
    eq = [[float(r["coeff"].get(j, F(0))) for j in range(45)] + [0.0] for r in problem["E"]]
    ub = [[-float(r["coeff"].get(j, F(0))) for j in range(45)] + [0.0] for r in problem["numeric_F"]]
    ub += [[-float(r["coeff"].get(j, F(0))) for j in range(45)] + [1.0] for r in problem["A"]]
    eb = [float(r["rhs"]) for r in problem["E"]]
    fb = [-float(r["rhs"]) for r in problem["numeric_F"]] + [-float(v) for v in problem["d"]]
    record = {"objective": [0] * 45 + [-1], "variables": 46, "occupancy_nonnegative": True, "tau_free": True,
              "Aeq_hex": [[[j, v.hex()] for j, v in enumerate(row) if v != 0] for row in eq], "beq_hex": [v.hex() for v in eb],
              "Aub_hex": [[[j, v.hex()] for j, v in enumerate(row) if v != 0] for row in ub], "bub_hex": [v.hex() for v in fb],
              "original_row_indices": {k: [r["index"] for r in problem[k]] for k in ("E", "F", "A")},
              "quality_row_transforms": [{"local_F_index": t["local_F_index"], "scale": pair(t["scale"]), "kappa": pair(t["kappa"])} for t in problem["quality_transforms"]]}
    return eq, eb, ub, fb, record


def one_root(problem, linprog, directory):
    work()
    eq, eb, ub, fb, inputs = numerical_problem(problem)
    warning_records, result, exception = [], None, None
    started_wall, started_cpu = time.monotonic(), time.process_time()
    with warnings.catch_warnings(record=True) as seen:
        warnings.simplefilter("always")
        try:
            COUNTS["solver_calls_entered"] += 1
            result = linprog([0.0] * 45 + [-1.0], A_ub=ub, b_ub=fb, A_eq=eq, b_eq=eb,
                             bounds=[(0.0, None)] * 45 + [(None, None)], method="highs-ds", options=dict(OPTIONS))
            COUNTS["solver_calls_returned"] += 1
        except (MemoryError, OSError) as exc:
            exception = {"type": type(exc).__name__, "message": str(exc), "resource_exception": True}
        except Exception as exc:
            exception = {"type": type(exc).__name__, "message": str(exc), "resource_exception": False}
        warning_records = [{"category": type(w.message).__name__, "message": str(w.message)} for w in seen]
    numerical = {"schema": "hepta.continuous-policy-slack-highs.numerical.v1", "context": problem["context"],
                 "method": "highs-ds", "options": OPTIONS, "inputs": inputs, "warnings": warning_records,
                 "exception": exception, "result": None if result is None else solver_record(result),
                 "CPU_seconds": time.process_time() - started_cpu, "wall_seconds": time.monotonic() - started_wall,
                 "numerical_status_is_not_a_certificate": True}
    publish(directory, "NUMERICAL_%02d.json" % problem["context"], numerical, sealing=True)
    COUNTS["numerical_records_saved"] += 1
    permitted = lambda text: (text.startswith("Unrecognized options detected:") and "'threads': 1" in text
                              and "'parallel': False" in text and text.endswith("These will be passed to HiGHS verbatim."))
    if any(not permitted(w["message"]) for w in warning_records):
        raise Limited("unconfirmed_solver_option_warning")
    if exception is not None:
        raise Limited("solver_exception_preserved:" + exception["type"])
    work()
    primal, primal_details = primal_proposal(problem, result.x)
    eq_marginals = getattr(getattr(result, "eqlin", None), "marginals", None)
    ineq_marginals = getattr(getattr(result, "ineqlin", None), "marginals", None)
    dual, dual_details = dual_proposal(problem, eq_marginals, ineq_marginals)
    lower, upper = q(primal["tau"]), None if dual is None else q(dual["upper"])
    need(upper is None or upper >= lower, "weak_duality_against_selected_primal")
    certificate = {"schema": "hepta.continuous-policy-slack-highs.root-certificate.v1", "context": problem["context"],
                   "matrix_sha256": MATRIX_SHA, "layer": "binary64_margin_counterpart",
                   "original_row_indices": inputs["original_row_indices"], "primal": primal, "dual": dual,
                   "primal_reconstruction": primal_details, "dual_reconstruction": dual_details,
                   "lower": pair(lower), "upper": None if upper is None else pair(upper),
                   "gap": None if upper is None else pair(sub(upper, lower)),
                   "exact_outer_optimum_closed": upper is not None and upper == lower,
                   "shared115_feasibility": None, "actual_float_residual_error_bound": None}
    publish(directory, "CERTIFICATE_%02d.json" % problem["context"], certificate)
    COUNTS["root_certificates_saved"] += 1
    return certificate


def aggregate(matrix, problems, certificates):
    need(len(certificates) == 8, "eight_saved_root_certificates")
    u = [q(value) for record in certificates for value in record["primal"]["occupancy"]]
    tau = min(q(record["lower"]) for record in certificates)
    for raw in matrix["E"]:
        need(dot(sparse(raw), u) == q(raw["rhs"]), "global_primal_E")
    for raw in matrix["F"]:
        need(dot(sparse(raw), u) >= q(raw["rhs"]), "global_primal_F")
    d = [q(v) for v in matrix["layers"]["binary64_margin_counterpart"]]
    for raw, rhs in zip(matrix["A"], d):
        need(sub(dot(sparse(raw), u), tau) >= rhs, "global_primal_A")
    dual, upper, selected = None, None, None
    available = [(q(r["upper"]), r["context"]) for r in certificates if r["upper"] is not None]
    if available:
        upper, selected = min(available)
        local = certificates[selected]["dual"]
        vectors = {"E": [F(0)] * 232, "F": [F(0)] * 1832, "A": [F(0)] * 24}
        for name, field in (("E", "y"), ("F", "z"), ("A", "lambda")):
            for row, value in zip(problems[selected][name], local[field]):
                vectors[name][row["index"]] = q(value)
        ey, fz, al = [transpose([{"coeff": sparse(row)} for row in matrix[name]], vectors[name], 360) for name in ("E", "F", "A")]
        w = [sub(sub(e, f), a) for e, f, a in zip(ey, fz, al)]
        need(all(v >= 0 for v in vectors["F"] + vectors["A"] + w) and total(vectors["A"]) == 1, "global_dual_all_360_columns")
        value = sub(sub(total(mul(q(row["rhs"]), v) for row, v in zip(matrix["E"], vectors["E"])),
                        total(mul(q(row["rhs"]), v) for row, v in zip(matrix["F"], vectors["F"]))),
                    total(mul(rhs, v) for rhs, v in zip(d, vectors["A"])))
        need(value == upper and upper >= tau, "global_upper_value_and_weak_duality")
        dual = {"y": pairs(vectors["E"]), "z": pairs(vectors["F"]), "lambda": pairs(vectors["A"])}
    payload = {"schema": "hepta.continuous-policy-feasibility.certificate.v1", "matrix_sha256": MATRIX_SHA,
               "layers": [{"layer": "binary64_margin_counterpart", "primal": {"occupancy": pairs(u), "tau": pair(tau)}, "dual": dual}], "span": None}
    summary = {"lower": pair(tau), "upper": None if upper is None else pair(upper),
               "gap": None if upper is None else pair(sub(upper, tau)), "upper_root": selected,
               "aggregation": "minimum_of_root_bounds_no_one_eighth_factor",
               "exact_margin_outer_feasible": True if tau >= 0 else None,
               "exact_margin_outer_infeasible": True if upper is not None and upper < 0 else None,
               "exact_outer_optimum_closed": upper is not None and upper == tau,
               "actual_float_gate_feasibility": None, "actual_float_residual_error_bound": None, "shared115_feasibility": None}
    return payload, summary


def configure_resources():
    need(platform.python_implementation() == "CPython" and sys.version_info[:3] == (3, 12, 16), "frozen_python_version")
    need(sys.platform == "linux" and sys.flags.isolated and sys.dont_write_bytecode, "isolated_linux_no_bytecode")
    before_env = {k: os.environ.get(k) for k in THREAD_ENV}
    for k in THREAD_ENV:
        os.environ[k] = "1"
    affinity = sorted(os.sched_getaffinity(0))
    need(bool(affinity), "nonempty_affinity")
    os.sched_setaffinity(0, {affinity[0]})
    old_nice = os.getpriority(os.PRIO_PROCESS, 0)
    if old_nice < 15:
        os.nice(15 - old_nice)
    requested = (("CPU", resource.RLIMIT_CPU, 40, 41), ("AS", resource.RLIMIT_AS, 512 * 1024**2, 512 * 1024**2),
                 ("FSIZE", resource.RLIMIT_FSIZE, 1048576, 1048576), ("NOFILE", resource.RLIMIT_NOFILE, 64, 64))
    limits = {}
    for name, kind, soft, hard in requested:
        inherited = resource.getrlimit(kind)
        new_hard = hard if inherited[1] == resource.RLIM_INFINITY else min(hard, inherited[1])
        new_soft = min(soft, new_hard) if inherited[0] == resource.RLIM_INFINITY else min(soft, new_hard, inherited[0])
        resource.setrlimit(kind, (new_soft, new_hard))
        limits[name] = {"inherited": list(inherited), "effective": list(resource.getrlimit(kind))}
    signal.signal(signal.SIGALRM, signal.SIG_DFL)
    signal.alarm(58)
    return {"python": sys.version, "executable": sys.executable, "thread_environment_before": before_env,
            "thread_environment_effective": {k: os.environ[k] for k in THREAD_ENV}, "affinity_before": affinity,
            "affinity_effective": sorted(os.sched_getaffinity(0)), "nice": os.getpriority(os.PRIO_PROCESS, 0),
            "limits": limits, "alarm_seconds": 58, "cgroup_enforced": False,
            "single_process_affinity_is_not_an_observed_thread_count": True,
            "work_wall_clock_starts_at_source_module_entry": True}


def admit(request):
    need(type(request) is dict and set(request) == {"schema", "source", "data", "output"}, "request_fields")
    need(request["schema"] == SCHEMA and request["source"]["path"] == str(Path(__file__).resolve()), "source_binding")
    read_pin(request["source"], 128 * 1024)
    expected = {"MATRICES.json", "BASELINE_WITNESS.json", "FEATURE_CONDITIONS.json", "CERTIFICATE_REVIEW.json", "RECEIPT.json", "MANIFEST.json"}
    need(type(request["data"]) is dict and set(request["data"]) == expected, "six_prior_originals")
    all_paths = [request["source"]["path"]] + [p["path"] for p in request["data"].values()]
    need(len(set(all_paths)) == len(all_paths), "distinct_input_paths")
    raws = {name: read_pin(request["data"][name]) for name in sorted(expected)}
    need(hashlib.sha256(raws["MATRICES.json"]).hexdigest() == MATRIX_SHA, "fixed_actual_matrix")
    manifest = parse(raws["MANIFEST.json"])
    need(manifest["manifest_excludes_itself"] is True and len(manifest["files"]) == 5, "prior_manifest_shape")
    need({entry["name"] for entry in manifest["files"]} == expected - {"MANIFEST.json"}, "prior_manifest_namespace")
    for entry in manifest["files"]:
        raw = raws[entry["name"]]
        need(len(raw) == entry["bytes"] and hashlib.sha256(raw).hexdigest() == entry["sha256"]
             and hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest() == entry["git_blob"], "prior_manifest_member")
    receipt = parse(raws["RECEIPT.json"])
    need(receipt["complete"] is True and receipt["status"] == "MATRIX_AND_SAVED_WITNESS_VERIFIED", "prior_completed_preparation")
    matrix, baseline = parse(raws["MATRICES.json"]), parse(raws["BASELINE_WITNESS.json"])
    need(matrix["schema"] == "hepta.continuous-policy-feasibility.matrix.v1" and type(matrix["variables"]) is list and len(matrix["variables"]) == 360, "matrix_schema")
    need((len(matrix["E"]), len(matrix["F"]), len(matrix["A"])) == (232, 1832, 24), "global_matrix_shape")
    need(len(baseline["occupancy"]) == 360 and matrix["tau_is_free_real"] is True, "baseline_and_free_tau")
    problems = [split_problem(matrix, baseline, c) for c in range(8)]
    for name in ("E", "F", "A"):
        need(sorted(r["index"] for p in problems for r in p[name]) == list(range(len(matrix[name]))), "complete_root_row_partition:" + name)
    return matrix, baseline, problems


def unchanged_inputs():
    for pin in INPUT_PINS:
        path = Path(pin["path"])
        st = path.lstat()
        need(stat.S_ISREG(st.st_mode) and st.st_size == pin["bytes"], "input_after_regular_size")
        with path.open("rb") as f:
            raw = f.read(pin["bytes"] + 1)
        need(len(raw) == pin["bytes"] and hashlib.sha256(raw).hexdigest() == pin["sha256"], "input_after_sha")


def seal_inventory(directory):
    work(sealing=True)
    need({p.name for p in directory.iterdir()} == {r["name"] for r in FILES}, "exact_output_namespace")
    total_bytes = 0
    for record in FILES:
        path = directory / record["name"]
        st = path.lstat()
        need(stat.S_ISREG(st.st_mode) and st.st_size <= 1048576, "sealed_regular_size")
        raw = path.read_bytes()
        need(raw.endswith(b"\n") and len(raw) == record["bytes"] and hashlib.sha256(raw).hexdigest() == record["sha256"], "sealed_output_identity")
        need(hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest() == record["git_blob"], "sealed_output_git_identity")
        total_bytes += len(raw)
    need(total_bytes <= LIMIT_BYTES, "sealed_total_bytes")


def main():
    directory, owned, resource_record, status, reason, exit_code = None, False, {}, "UNKNOWN_PREFIX", None, 1
    before_after_verified, completed_summary = False, None
    try:
        resource_record = configure_resources()
        raw_request = sys.stdin.buffer.read(16385)
        need(len(raw_request) <= 16384, "request_size")
        request = parse(raw_request)
        matrix, baseline, problems = admit(request)
        directory = Path(request["output"])
        need(directory.is_absolute() and not directory.exists() and not directory.is_symlink(), "new_absolute_output")
        directory.mkdir(mode=0o700)
        owned = True
        versions = {name: importlib.metadata.version(name) for name in ("numpy", "scipy")}
        need(versions == {"numpy": "2.3.5", "scipy": "1.17.0"}, "frozen_package_metadata")
        import numpy
        import scipy
        from scipy.optimize import linprog
        need(numpy.__version__ == "2.3.5" and scipy.__version__ == "1.17.0", "frozen_imported_versions")
        publish(directory, "ADMISSION.json", {"schema": "hepta.continuous-policy-slack-highs.admission.v1",
                "matrix_sha256": MATRIX_SHA, "request_sha256": hashlib.sha256(raw_request).hexdigest(), "input_pins": INPUT_PINS,
                "runtime": resource_record, "packages": versions, "root_order": list(range(8)), "numerical_options": OPTIONS,
                "row_shapes_per_root": [29, 229, 3], "grid_bits": 48, "lambda_cap": None,
                "original_kappa_preserved": True, "layer": "binary64_margin_counterpart",
                "no_shared_NN_realization_or_actual_float_error_claim": True}, 131072)
        certificates = [one_root(p, linprog, directory) for p in problems]
        payload, completed_summary = aggregate(matrix, problems, certificates)
        publish(directory, "GLOBAL_CERTIFICATE.json", payload)
        unchanged_inputs()
        before_after_verified = True
        status = "BOUNDED_LP_PROPOSALS_AND_EXACT_CHECKS_COMPLETE"
        publish(directory, "RESULT.json", {"schema": "hepta.continuous-policy-slack-highs.result.v1", "status": status,
                "matrix_sha256": MATRIX_SHA, "global": completed_summary,
                "roots": [{k: record[k] for k in ("context", "lower", "upper", "gap", "exact_outer_optimum_closed")} for record in certificates],
                "counts": dict(COUNTS), "all_original_floor_rows_checked": 32,
                "no_new_model_exp_log_rank_calls": True, "numerical_success_does_not_authorize_adoption": True}, 131072)
        need(COUNTS["solver_calls_entered"] == COUNTS["solver_calls_returned"] == COUNTS["numerical_records_saved"] == COUNTS["root_certificates_saved"] == 8, "eight_complete_call_records")
        exit_code = 0
    except (Limited, MemoryError) as exc:
        status, reason = "UNKNOWN_RESOURCE_OR_NUMERICAL_LIMIT", type(exc).__name__ + ":" + str(exc)
    except Rejected as exc:
        status, reason = "REJECTED_INPUT_OR_EXACT_CHECK", str(exc)
    except OSError as exc:
        status, reason = "UNKNOWN_IO_OR_PUBLICATION", type(exc).__name__ + ":" + str(exc.errno)
    except Exception as exc:
        status, reason = "UNKNOWN_IMPLEMENTATION", type(exc).__name__ + ":" + str(exc)
    primary_status, primary_reason, primary_exit_code = status, reason, exit_code
    primary_counts = dict(COUNTS)
    publication_complete = False
    try:
        if not owned or UNSEALED:
            raise Limited("publication_not_sealable")
        publish(directory, "RECEIPT.json", {"schema": "hepta.continuous-policy-slack-highs.receipt.v1", "status": status,
                "reason": reason, "complete": exit_code == 0, "counts": dict(COUNTS), "input_pins": INPUT_PINS,
                "input_before_after_sha_verified": before_after_verified, "program_intentionally_writes_inputs": False,
                "CPU_seconds": time.process_time(), "wall_seconds": time.monotonic() - START,
                "maxrss_bytes_linux": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024,
                "runtime": resource_record, "model_calls": 0, "exp_calls": 0, "log_calls": 0, "rank_calls": 0,
                "fraction_counter_scope": "checked wrappers only; excludes constructors, comparisons, negation, and HiGHS arithmetic",
                "scientific_layer": "fixed_P21_outer_occupation_LP_not_shared115_training",
                "normal_exit0_and_manifest_required": True}, 131072, sealing=True)
        seal_inventory(directory)
        publish(directory, "MANIFEST.json", {"schema": "hepta.continuous-policy-slack-highs.manifest.v1", "files": list(FILES),
                "manifest_excludes_itself": True, "normal_exit0_and_full_manifest_required": True}, 131072, sealing=True)
        seal_inventory(directory)
        need(exit_code != 0 or len(FILES) == 21, "complete_file_count")
        publication_complete = True
    except Exception as exc:
        status, reason, exit_code = "UNKNOWN_PUBLICATION_PREFIX", type(exc).__name__ + ":" + str(exc), 1
    signal.alarm(0)
    print(json.dumps({"status": status, "reason": reason, "publication_complete": publication_complete,
                      "primary_status": primary_status, "primary_reason": primary_reason,
                      "primary_exit_code": primary_exit_code, "primary_counts": primary_counts, "counts": dict(COUNTS),
                      "files": len(FILES), "bytes": sum(p["bytes"] for p in FILES), "exit_code": exit_code}, sort_keys=True))
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
