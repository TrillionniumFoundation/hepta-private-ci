"""Exact four-share scalar-risk allocator. Pure math; no runtime/model imports."""
from fractions import Fraction as Q
from math import isqrt
import hashlib
import json
import re

INPUT_SHA256 = "62898e14a2a0583a7f726115a968fe0bf9834d8ca7c2636e95db81ac5e0892a1"
BITS = 96
SCALE = 1 << BITS
WORD_BITS = 1024
MAX_OPS = 2000000
MAX_QP = 203
MAX_SYSTEMS = 3045
MAX_ROOTS = 10
QP_FILE_CAP = 512 * 1024
SUMMARY_CAP = 256 * 1024
TOTAL_CAP = 128 * 1024 * 1024
DECIMAL = re.compile(r"0|-?[1-9][0-9]*\Z")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def bounded(x):
    require(type(x) is Q and max(abs(x.numerator).bit_length(), x.denominator.bit_length()) <= WORD_BITS,
            "bounded canonical Fraction")
    return x


def wire(x):
    if type(x) is Q:
        return [str(x.numerator), str(x.denominator)]
    if type(x) is dict:
        require(all(type(k) is str for k in x), "string object keys")
        return {k: wire(v) for k, v in x.items()}
    if type(x) in (list, tuple):
        return [wire(v) for v in x]
    require(x is None or type(x) in (str, int, bool), "registered wire type")
    return x


def canonical(x):
    return json.dumps(wire(x), ensure_ascii=True, allow_nan=False,
                      sort_keys=True, separators=(",", ":")).encode("ascii") + b"\n"


def parse_q(x, bits=16):
    require(type(x) is list and len(x) == 2, "rational pair")
    require(all(type(t) is str and len(t) <= 320 and DECIMAL.fullmatch(t) for t in x),
            "canonical decimal strings")
    n, d = int(x[0]), int(x[1])
    require(d > 0 and max(abs(n).bit_length(), d.bit_length()) <= bits, "input rational word bound")
    value = Q(n, d)
    require(wire(value) == x, "reduced rational")
    return value


def load_fixed(raw):
    require(type(raw) is bytes and hashlib.sha256(raw).hexdigest() == INPUT_SHA256,
            "complete fixed input identity")
    def pairs(items):
        result = {}
        for k, v in items:
            require(k not in result, "duplicate JSON key")
            result[k] = v
        return result
    def reject(_):
        raise ValueError("floating/nonfinite JSON number")
    data = json.loads(raw, object_pairs_hook=pairs, parse_float=reject, parse_constant=reject)
    require(set(data) == {"schema", "dimension", "feasible_set", "bisection_steps",
                         "sqrt_scale_bits", "gap_target", "cases"}, "fixed top keys")
    require(type(data["dimension"]) is int and data["dimension"] == 4
            and data["feasible_set"] == "bare_simplex_only"
            and type(data["bisection_steps"]) is int and data["bisection_steps"] == 64
            and type(data["sqrt_scale_bits"]) is int and data["sqrt_scale_bits"] == 96,
            "fixed dimension/search/root contract")
    require(len(data["cases"]) == 5, "five registered cases")
    cases = []
    for row in data["cases"]:
        require(set(row) == {"id", "r", "R_diagonal", "L", "z0", "beta",
                             "expected_weights", "expected_value"}, "bare-simplex fields only")
        c = {"id": row["id"], "r": tuple(map(parse_q, row["r"])),
             "R": tuple(map(parse_q, row["R_diagonal"])),
             "L": tuple(tuple(map(parse_q, v)) for v in row["L"]),
             "z0": tuple(map(parse_q, row["z0"])), "beta": parse_q(row["beta"]),
             "expected_weights": None if row["expected_weights"] is None
                else tuple(map(parse_q, row["expected_weights"])),
             "expected_value": None if row["expected_value"] is None else parse_q(row["expected_value"])}
        require(len(c["r"]) == len(c["R"]) == 4 and all(v > 0 for v in c["R"])
                and 1 <= len(c["L"]) <= 4 and all(len(v) == 4 for v in c["L"])
                and len(c["z0"]) == len(c["L"]) and c["beta"] >= 0, "registered dimensions/domain")
        cases.append(c)
    return cases, parse_q(data["gap_target"], 48)


class Ops:
    def __init__(self):
        self.arithmetic = 0
        self.qp = 0
        self.systems = 0
        self.roots = 0

    def apply(self, kind, a, b):
        bounded(a)
        bounded(b)
        require(self.arithmetic < MAX_OPS, "Fraction operation cap")
        self.arithmetic += 1
        if kind == "add":
            out = a + b
        elif kind == "sub":
            out = a - b
        elif kind == "mul":
            out = a * b
        else:
            require(kind == "div" and b != 0, "nonzero Fraction division")
            out = a / b
        return bounded(out)

    def add(self, a, b): return self.apply("add", a, b)
    def sub(self, a, b): return self.apply("sub", a, b)
    def mul(self, a, b): return self.apply("mul", a, b)
    def div(self, a, b): return self.apply("div", a, b)

    def dot(self, a, b):
        require(len(a) == len(b), "dot shape")
        result = Q(0)
        for x, y in zip(a, b):
            result = self.add(result, self.mul(x, y))
        return result

    def counts(self):
        return {"fraction_operations": self.arithmetic, "qp_evaluations": self.qp,
                "support_systems": self.systems, "integer_isqrt_calls": self.roots}


def matrices(c, o):
    L, z0 = c["L"], c["z0"]
    columns = [tuple(row[i] for row in L) for i in range(4)]
    M = tuple(tuple(o.dot(columns[i], columns[j]) for j in range(4)) for i in range(4))
    m = tuple(o.dot(col, z0) for col in columns)
    vertex_variances = []
    for col in columns:
        z = tuple(o.add(z0[j], col[j]) for j in range(len(z0)))
        vertex_variances.append(o.dot(z, z))
    return M, m, max(vertex_variances), tuple(vertex_variances)


def solve_system(matrix, rhs, o, progress):
    n = len(rhs)
    require(2 <= n <= 5 and len(matrix) == n and all(len(row) == n for row in matrix),
            "KKT system dimension")
    require(o.systems < MAX_SYSTEMS, "support system cap")
    o.systems += 1
    aug = [list(row) + [rhs[i]] for i, row in enumerate(matrix)]
    progress["elimination_current"] = aug
    for col in range(n):
        progress["pivot_column"] = col
        pivot = next((i for i in range(col, n) if aug[i][col] != 0), None)
        require(pivot is not None, "positive-definite bordered KKT is nonsingular")
        aug[col], aug[pivot] = aug[pivot], aug[col]
        divisor = aug[col][col]
        aug[col] = [o.div(x, divisor) for x in aug[col]]
        for row in range(n):
            if row == col or aug[row][col] == 0:
                continue
            factor = aug[row][col]
            aug[row] = [o.sub(aug[row][j], o.mul(factor, aug[col][j])) for j in range(n + 1)]
    return tuple(aug[i][-1] for i in range(n))


def joint(c, a, o):
    z = tuple(o.add(c["z0"][j], o.dot(c["L"][j], a)) for j in range(len(c["L"])))
    return z, o.dot(z, z)


def evaluate_tau(c, M, m, tau, index, phase, o, context):
    start_ops = o.arithmetic
    require(o.qp < MAX_QP and tau >= 0, "finite nonnegative tau calls")
    o.qp += 1
    B = tuple(tuple(o.add(c["R"][i] if i == j else Q(0), o.mul(tau, M[i][j]))
                    for j in range(4)) for i in range(4))
    rt = tuple(o.sub(c["r"][i], o.mul(tau, m[i])) for i in range(4))
    candidates = []
    context.update({"case_id": c["id"], "tau": tau, "phase": phase,
                    "supports": candidates, "pending_support": None})
    for mask in range(1, 16):
        S = tuple(i for i in range(4) if mask & (1 << i))
        A = tuple(tuple(B[i][j] for j in S) + (Q(1),) for i in S) + ((Q(1),) * len(S) + (Q(0),),)
        rhs = tuple(rt[i] for i in S) + (Q(1),)
        pending = {"mask": mask, "support": S, "matrix": A, "rhs": rhs}
        context["pending_support"] = pending
        solution = solve_system(A, rhs, o, pending)
        a = [Q(0)] * 4
        for i, value in zip(S, solution[:-1]):
            a[i] = value
        a = tuple(a)
        lam = solution[-1]
        residual = tuple(o.sub(o.dot(A[i], solution), rhs[i]) for i in range(len(rhs)))
        slack = tuple(o.add(o.sub(o.dot(B[i], a), rt[i]), lam) for i in range(4))
        complementarity = tuple(o.mul(a[i], slack[i]) for i in range(4))
        total = o.dot((Q(1),) * 4, a)
        require(all(x == 0 for x in residual) and total == 1
                and all(x == 0 for x in complementarity), "complete exact linear/KKT equations")
        z, variance = joint(c, a, o)
        equation = o.sub(o.mul(o.mul(tau, tau), o.add(Q(1), variance)),
                         o.mul(c["beta"], c["beta"]))
        rejection = ["NEGATIVE_WEIGHT:%d" % i for i in range(4) if a[i] < 0]
        rejection += ["NEGATIVE_SLACK:%d" % i for i in range(4) if slack[i] < 0]
        record = {"mask": mask, "support": S, "matrix": A, "rhs": rhs, "solution": solution,
                  "weights": a, "lambda": lam, "linear_residuals": residual,
                  "simplex_sum": total, "slack": slack, "complementarity": complementarity,
                  "z": z, "variance": variance, "equation_value": equation,
                  "equation_sign": (equation > 0) - (equation < 0),
                  "rejection_codes": rejection, "kkt_passed": not rejection}
        require(len(canonical(record)) <= 24 * 1024, "complete support record cap")
        candidates.append(record)
        context["pending_support"] = None
    valid = [row for row in candidates if row["kkt_passed"]]
    require(valid and all(row["weights"] == valid[0]["weights"] for row in valid),
            "one unique full QP weight vector across all valid support descriptions")
    selected = valid[0]
    require(o.arithmetic - start_ops <= 8192, "per-tau arithmetic cap")
    return {"schema": "ndu.scalar-simplex.tau.v1", "case_id": c["id"], "index": index,
            "phase": phase, "tau": tau, "M": M, "m": m, "B": B, "r_tau": rt,
            "supports": candidates, "valid_masks": [x["mask"] for x in valid],
            "chosen_mask": selected["mask"], "weights": selected["weights"],
            "lambda": selected["lambda"], "slack": selected["slack"],
            "z": selected["z"], "variance": selected["variance"],
            "equation_value": selected["equation_value"], "equation_sign": selected["equation_sign"],
            "fraction_operations": o.arithmetic - start_ops}


def root_witness(rad, o, progress):
    bounded(rad)
    progress["pending_root_operand"] = rad
    require(rad >= 1, "final risk square root domain")
    require(o.roots < MAX_ROOTS, "only final candidate/uniform square roots")
    o.roots += 1
    n, d = rad.numerator, rad.denominator
    scaled = n * SCALE * SCALE
    k = isqrt(scaled // d)
    lower_sq, upper_sq = k * k * d, (k + 1) * (k + 1) * d
    require(lower_sq <= scaled < upper_sq, "rational Q96 root square witness")
    exact = lower_sq == scaled
    lo, hi = Q(k, SCALE), Q(k if exact else k + 1, SCALE)
    witness = {"radicand": rad, "scale_bits": 96, "scaled_numerator": str(scaled),
            "denominator": str(d), "floor": str(k),
            "floor_square_times_denominator": str(lower_sq),
            "next_square_times_denominator": str(upper_sq), "exact": exact,
            "interval": {"lo": lo, "hi": hi}}
    progress["last_root_witness"] = witness
    return witness


def final_objective(c, a, eta, o, progress):
    require(len(a) == 4 and all(x >= 0 for x in a) and o.dot((Q(1),) * 4, a) == 1,
            "original objective only at feasible shares")
    z, variance = joint(c, a, o)
    rad = o.add(Q(1), variance)
    root = root_witness(rad, o, progress)
    low, high = root["interval"]["lo"], root["interval"]["hi"]
    reward = o.dot(c["r"], a)
    quad = o.dot(c["R"], tuple(o.mul(x, x) for x in a))
    base = o.sub(reward, o.div(quad, Q(2)))
    value = {"lo": o.sub(base, o.mul(c["beta"], o.sub(high, Q(1)))),
             "hi": o.sub(base, o.mul(c["beta"], o.sub(low, Q(1))))}
    multiplier = o.div(c["beta"], high), o.div(c["beta"], low)
    gradient = []
    for i in range(4):
        y = o.dot(tuple(row[i] for row in c["L"]), z)
        terms = tuple(o.mul(t, y) for t in multiplier)
        gbase = o.sub(c["r"][i], o.mul(c["R"][i], a[i]))
        gradient.append({"lo": o.sub(gbase, max(terms)), "hi": o.sub(gbase, min(terms))})
    raw_gap = o.sub(max(x["hi"] for x in gradient), o.dot(a, tuple(x["lo"] for x in gradient)))
    gap = max(Q(0), raw_gap)
    distance_squared = o.div(o.mul(Q(2), gap), eta)
    return {"weights": a, "z": z, "variance": variance, "root": root,
            "linear_reward": reward, "quadratic_form": quad, "nonrisk_value": base,
            "value_interval": value, "gradient_intervals": gradient,
            "gap_upper_before_nonnegative_max": raw_gap, "gap_upper": gap,
            "eta": eta, "distance_squared_upper": distance_squared}


class AllocationFailure(RuntimeError):
    def __init__(self, message, prefix, pending_name=None, pending_bytes=None):
        super().__init__(message)
        self.prefix = prefix
        self.pending_name = pending_name
        self.pending_bytes = pending_bytes


def produce_registered(input_bytes, put):
    """Pure arithmetic callback API. A separate owner must supply durable bounded I/O."""
    cases, target = load_fixed(input_bytes)
    o = Ops()
    charged = 0
    writes = []
    completed = []
    context = {}
    pending_name = pending_bytes = None

    def emit(name, value=None, raw=None, cap=SUMMARY_CAP):
        nonlocal charged, pending_name, pending_bytes
        body = canonical(value) if raw is None else raw
        require(type(body) is bytes and len(body) <= cap, "complete output single-file cap")
        charged += len(body)
        pending_name, pending_bytes = name, body
        require(charged <= TOTAL_CAP and len(writes) < 210, "nonrefundable complete output cap")
        descriptor = {"path": name, "bytes": len(body), "sha256": hashlib.sha256(body).hexdigest()}
        writes.append(descriptor)
        put(name, body)
        pending_name = pending_bytes = None
        return descriptor

    try:
        emit("INPUT.original.json", raw=input_bytes)
        for case_index, c in enumerate(cases):
            M, m, vmax, vertex_variances = matrices(c, o)
            eta = min(c["R"])
            trace, steps = [], []
            context = {"case_id": c["id"], "completed_tau_files": trace}
            def assess(tau, phase):
                index = len(trace)
                record = evaluate_tau(c, M, m, tau, index, phase, o, context)
                descriptor = emit("cases/c%02d_qp_%03d.json" % (case_index, index),
                                  record, cap=QP_FILE_CAP)
                trace.append({"index": index, "phase": phase, "tau": tau,
                              "sign": record["equation_sign"], "file": descriptor})
                return record
            beta = c["beta"]
            if beta == 0:
                low = high = Q(0)
                selected = assess(Q(0), "beta_zero")
                reason = "BETA_ZERO"
                initial = {"lo": low, "hi": high}
            else:
                low, high = o.div(beta, o.add(Q(1), vmax)), beta
                initial = {"lo": low, "hi": high}
                left = assess(low, "lower")
                require(left["equation_sign"] <= 0, "lower sign")
                if low == high or left["equation_sign"] == 0:
                    require(left["equation_sign"] == 0, "collapsed endpoint root")
                    high = low
                    selected, reason = left, "EXACT_LOWER"
                else:
                    right = assess(high, "upper")
                    require(right["equation_sign"] >= 0, "upper sign")
                    if right["equation_sign"] == 0:
                        low = high
                        selected, reason = right, "EXACT_UPPER"
                    else:
                        selected = None
                        for iteration in range(64):
                            old = {"lo": low, "hi": high}
                            middle = o.div(o.add(low, high), Q(2))
                            candidate = assess(middle, "midpoint")
                            sign = candidate["equation_sign"]
                            if sign == 0:
                                low = high = middle
                                selected = candidate
                            elif sign < 0:
                                low = middle
                            else:
                                high = middle
                            steps.append({"iteration": iteration, "before": old,
                                          "qp_index": candidate["index"], "sign": sign,
                                          "after": {"lo": low, "hi": high}})
                            if selected is not None:
                                break
                        if selected is None:
                            selected = assess(o.div(o.add(low, high), Q(2)), "final_midpoint")
                            reason = "ITERATION_CAP"
                        else:
                            reason = "EXACT_MIDPOINT"
            context["phase"] = "candidate_original_objective"
            context["candidate_weights"] = selected["weights"]
            candidate = final_objective(c, selected["weights"], eta, o, context)
            context["candidate_original_objective"] = candidate
            context["phase"] = "uniform_original_objective"
            uniform = final_objective(c, (Q(1, 4),) * 4, eta, o, context)
            context["uniform_original_objective"] = uniform
            gain = {"lo": o.sub(candidate["value_interval"]["lo"], uniform["value_interval"]["hi"]),
                    "hi": o.sub(candidate["value_interval"]["hi"], uniform["value_interval"]["lo"])}
            if c["expected_weights"] is not None:
                require(selected["weights"] == c["expected_weights"], "registered analytic weights")
            if c["expected_value"] is not None:
                require(candidate["value_interval"] == {"lo": c["expected_value"], "hi": c["expected_value"]},
                        "registered exact original objective")
            result = {"schema": "ndu.scalar-simplex.case.v1", "case_id": c["id"],
                      "M": M, "m": m, "vertex_variances": vertex_variances, "Vmax": vmax,
                      "eta": eta, "target": target, "tau_trace": trace, "bisection_steps": steps,
                      "initial_bracket": initial, "final_bracket": {"lo": low, "hi": high},
                      "selected_qp_index": selected["index"], "termination": reason,
                      "candidate": candidate, "uniform": uniform, "candidate_minus_uniform": gain,
                      "status": "GAP_TARGET_MET" if candidate["gap_upper"] <= target else "BUDGET_HOLD",
                      "registered_expected_weights": c["expected_weights"],
                      "registered_expected_value": c["expected_value"]}
            descriptor = emit("cases/c%02d_RESULT.json" % case_index, result)
            completed.append({"case_id": c["id"], "file": descriptor, "status": result["status"],
                              "weights": selected["weights"], "gap_upper": candidate["gap_upper"],
                              "distance_squared_upper": candidate["distance_squared_upper"],
                              "value_interval": candidate["value_interval"],
                              "candidate_minus_uniform": gain, "qp_count": len(trace)})
            context = {}
        result = {"schema": "ndu.scalar-simplex.result.v1", "input_sha256": INPUT_SHA256,
                  "operator": "r.a-0.5*a.R.a-beta*(sqrt(1+norm(z0+L.a)^2)-1)",
                  "feasible_set": "bare_simplex_only", "R_scope": "strictly_positive_diagonal",
                  "cases": completed, "counts": o.counts(),
                  "status": "ALL_GAP_TARGETS_MET" if all(x["status"] == "GAP_TARGET_MET" for x in completed)
                            else "BUDGET_HOLD",
                  "retained_before_result": {"files": len(writes), "charged_bytes": charged,
                                             "reservation_refunds": 0},
                  "new_model_native_codec_calls": 0, "external_lifecycle": None}
        emit("RESULT.json", result)
        return {"result": wire(result), "retained_after_result":
                {"files": len(writes), "charged_bytes": charged, "reservation_refunds": 0}}
    except Exception as exc:
        prefix = {"schema": "ndu.scalar-simplex.failure-prefix.v1", "completed_cases": completed,
                  "current": context, "attempted_files": writes, "counts": o.counts(),
                  "charged_bytes": charged, "reservation_refunds": 0}
        raise AllocationFailure(type(exc).__name__ + ": " + str(exc)[:512],
                                wire(prefix), pending_name, pending_bytes) from exc

