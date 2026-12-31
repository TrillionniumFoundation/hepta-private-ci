"""Independent saved KKT, square and original-gap verifier. No producer/isqrt."""
from fractions import Fraction as Q
import hashlib
import json
import re

INPUT_SHA256 = "62898e14a2a0583a7f726115a968fe0bf9834d8ca7c2636e95db81ac5e0892a1"
DECIMAL = re.compile(r"0|-?[1-9][0-9]*\Z")
SCALE = 1 << 96
FILE_CAP = 512 * 1024
TOTAL_CAP = 128 * 1024 * 1024
QP_KEYS = {"schema", "case_id", "index", "phase", "tau", "M", "m", "B", "r_tau",
           "supports", "valid_masks", "chosen_mask", "weights", "lambda", "slack",
           "z", "variance", "equation_value", "equation_sign", "fraction_operations"}


def check(ok, why):
    if not ok:
        raise ValueError(why)


def exact(a, b):
    if type(a) is not type(b): return False
    if type(a) is dict:
        return a.keys() == b.keys() and all(exact(a[k], b[k]) for k in a)
    if type(a) is list:
        return len(a) == len(b) and all(exact(x, y) for x, y in zip(a, b))
    return a == b


def wire(x):
    if type(x) is Q: return [str(x.numerator), str(x.denominator)]
    if type(x) in (list, tuple): return [wire(v) for v in x]
    if type(x) is dict: return {k: wire(v) for k, v in x.items()}
    return x


def integer(x, bits=2048):
    check(type(x) is str and len(x) <= 640 and DECIMAL.fullmatch(x), "integer word")
    n = int(x)
    check(abs(n).bit_length() <= bits, "integer bit cap")
    return n


def rational(x, bits=1024):
    check(type(x) is list and len(x) == 2, "rational pair")
    n, d = integer(x[0], bits), integer(x[1], bits)
    check(d > 0, "positive denominator")
    q = Q(n, d)
    check(wire(q) == x, "reduced exact rational")
    return q


def vector(x, size):
    check(type(x) is list and len(x) == size, "vector shape")
    return tuple(rational(v) for v in x)


def dot(a, b):
    check(len(a) == len(b), "dot shape")
    return sum((x * y for x, y in zip(a, b)), Q(0))


def canonical(x):
    return json.dumps(wire(x), ensure_ascii=True, allow_nan=False,
                      sort_keys=True, separators=(",", ":")).encode("ascii") + b"\n"


def parse(raw, cap=FILE_CAP, canonical_required=True):
    check(type(raw) is bytes and len(raw) <= cap, "whole file cap")
    def pairs(items):
        out = {}
        for k, v in items:
            check(k not in out, "duplicate JSON key")
            out[k] = v
        return out
    def num(s):
        check(len(s) <= 10, "metadata integer cap")
        return int(s)
    def reject(_):
        raise ValueError("floating/nonfinite JSON")
    data = json.loads(raw, object_pairs_hook=pairs, parse_int=num,
                      parse_float=reject, parse_constant=reject)
    if canonical_required:
        check(canonical(data) == raw, "canonical original JSON")
    return data


def inputs(raw):
    check(type(raw) is bytes and hashlib.sha256(raw).hexdigest() == INPUT_SHA256,
          "complete fixed input SHA")
    data = parse(raw, canonical_required=False)
    cases = []
    check(type(data["cases"]) is list and len(data["cases"]) == 5, "five cases")
    for row in data["cases"]:
        check(type(row) is dict and set(row) == {
            "id", "r", "R_diagonal", "L", "z0", "beta", "expected_weights", "expected_value"},
            "no additional linear budget fields")
        r, R = vector(row["r"], 4), vector(row["R_diagonal"], 4)
        check(all(x > 0 for x in R), "strictly positive diagonal R")
        check(type(row["L"]) is list and 1 <= len(row["L"]) <= 4, "risk dimension")
        L = tuple(vector(v, 4) for v in row["L"])
        z0 = vector(row["z0"], len(L))
        beta = rational(row["beta"])
        check(beta >= 0, "nonnegative beta")
        cases.append({"id": row["id"], "r": r, "R": R, "L": L, "z0": z0, "beta": beta,
                      "expected_weights": None if row["expected_weights"] is None else vector(row["expected_weights"], 4),
                      "expected_value": None if row["expected_value"] is None else rational(row["expected_value"])})
    return cases, rational(data["gap_target"])


def setup(c):
    L, z = c["L"], c["z0"]
    M = tuple(tuple(sum((row[i] * row[j] for row in L), Q(0))
                    for j in range(4)) for i in range(4))
    m = tuple(sum((L[k][i] * z[k] for k in range(len(L))), Q(0)) for i in range(4))
    corners = tuple(sum(((z[k] + L[k][i]) ** 2 for k in range(len(L))), Q(0))
                    for i in range(4))
    return M, m, max(corners), corners


def actual_z_and_variance(c, M, m, a):
    z = tuple(c["z0"][k] + dot(c["L"][k], a) for k in range(len(c["L"])))
    expanded = dot(c["z0"], c["z0"]) + 2 * dot(m, a) + dot(a, tuple(dot(row, a) for row in M))
    check(expanded == dot(z, z) and expanded >= 0, "full Gram cross terms and shifted variance")
    return z, expanded


def audit_tau(data, c, M, m, index):
    check(type(data) is dict and set(data) == QP_KEYS, "complete tau keys")
    tau = rational(data["tau"])
    check(tau >= 0, "tau nonnegative")
    B = tuple(tuple((c["R"][i] if i == j else Q(0)) + tau * M[i][j]
                    for j in range(4)) for i in range(4))
    rt = tuple(c["r"][i] - tau * m[i] for i in range(4))
    check(type(data["supports"]) is list and len(data["supports"]) == 15, "all fifteen supports")
    expected_supports, valid = [], []
    for mask, saved in enumerate(data["supports"], 1):
        check(type(saved) is dict, "support record")
        S = tuple(i for i in range(4) if mask & (1 << i))
        A = tuple(tuple(B[i][j] for j in S) + (Q(1),) for i in S) + ((Q(1),) * len(S) + (Q(0),),)
        rhs = tuple(rt[i] for i in S) + (Q(1),)
        solution = vector(saved["solution"], len(S) + 1)
        a = [Q(0)] * 4
        for i, value in zip(S, solution[:-1]):
            a[i] = value
        a, lam = tuple(a), solution[-1]
        residual = tuple(dot(row, solution) - rhs[i] for i, row in enumerate(A))
        check(all(v == 0 for v in residual), "saved KKT linear original equations")
        slack = tuple(dot(B[i], a) - rt[i] + lam for i in range(4))
        complement = tuple(a[i] * slack[i] for i in range(4))
        total = sum(a, Q(0))
        check(total == 1 and all(v == 0 for v in complement), "simplex and complementarity equations")
        z, variance = actual_z_and_variance(c, M, m, a)
        f = tau * tau * (1 + variance) - c["beta"] * c["beta"]
        reject = ["NEGATIVE_WEIGHT:%d" % i for i in range(4) if a[i] < 0]
        reject += ["NEGATIVE_SLACK:%d" % i for i in range(4) if slack[i] < 0]
        expected = {"mask": mask, "support": S, "matrix": A, "rhs": rhs, "solution": solution,
                    "weights": a, "lambda": lam, "linear_residuals": residual,
                    "simplex_sum": total, "slack": slack, "complementarity": complement,
                    "z": z, "variance": variance, "equation_value": f,
                    "equation_sign": (f > 0) - (f < 0),
                    "rejection_codes": reject, "kkt_passed": not reject}
        check(exact(saved, wire(expected)), "complete support/system/KKT/variance/sign identity")
        check(len(canonical(saved)) <= 24 * 1024, "support record bytes")
        expected_supports.append(expected)
        if not reject:
            valid.append(expected)
    check(valid and all(x["weights"] == valid[0]["weights"] for x in valid),
          "all valid support descriptions have one common solution")
    chosen = valid[0]
    count = data["fraction_operations"]
    check(type(count) is int and 1 <= count <= 8192, "reported per-tau arithmetic counter cap")
    expected = {"schema": "ndu.scalar-simplex.tau.v1", "case_id": c["id"], "index": index,
                "phase": data["phase"], "tau": tau, "M": M, "m": m, "B": B, "r_tau": rt,
                "supports": expected_supports, "valid_masks": [x["mask"] for x in valid],
                "chosen_mask": chosen["mask"], "weights": chosen["weights"],
                "lambda": chosen["lambda"], "slack": chosen["slack"], "z": chosen["z"],
                "variance": chosen["variance"], "equation_value": chosen["equation_value"],
                "equation_sign": chosen["equation_sign"], "fraction_operations": count}
    check(exact(data, wire(expected)), "complete tau record")
    return {"index": index, "phase": data["phase"], "tau": tau, "weights": chosen["weights"],
            "sign": chosen["equation_sign"], "fraction_operations": count}


def audit_search(c, vmax, saved_case, qs):
    at, steps = 0, []
    def take(tau, phase):
        nonlocal at
        check(at < len(qs), "required tau evaluation missing")
        row = qs[at]
        check(row["tau"] == tau and row["phase"] == phase, "registered exact tau/phase")
        at += 1
        return row
    beta = c["beta"]
    if beta == 0:
        low = high = Q(0)
        initial = {"lo": low, "hi": high}
        chosen = take(Q(0), "beta_zero")
        check(chosen["sign"] == 0, "beta-zero equation")
        reason = "BETA_ZERO"
    else:
        low, high = beta / (1 + vmax), beta
        initial = {"lo": low, "hi": high}
        left = take(low, "lower")
        check(left["sign"] <= 0, "root bracket lower")
        if low == high or left["sign"] == 0:
            check(left["sign"] == 0, "collapsed exact lower")
            high = low
            chosen, reason = left, "EXACT_LOWER"
        else:
            right = take(high, "upper")
            check(right["sign"] >= 0, "root bracket upper")
            if right["sign"] == 0:
                low = high
                chosen, reason = right, "EXACT_UPPER"
            else:
                chosen = None
                for iteration in range(64):
                    old = {"lo": low, "hi": high}
                    middle = (low + high) / 2
                    row = take(middle, "midpoint")
                    if row["sign"] == 0:
                        low = high = middle
                        chosen = row
                    elif row["sign"] < 0:
                        low = middle
                    else:
                        high = middle
                    steps.append({"iteration": iteration, "before": old,
                                  "qp_index": row["index"], "sign": row["sign"],
                                  "after": {"lo": low, "hi": high}})
                    if chosen is not None:
                        break
                if chosen is None:
                    chosen, reason = take((low + high) / 2, "final_midpoint"), "ITERATION_CAP"
                else:
                    reason = "EXACT_MIDPOINT"
    check(at == len(qs), "no skipped/extra tau evaluations")
    for key, value in (("initial_bracket", initial), ("final_bracket", {"lo": low, "hi": high}),
                       ("bisection_steps", steps), ("selected_qp_index", chosen["index"]),
                       ("termination", reason)):
        check(exact(saved_case[key], wire(value)), "exact bisection history: " + key)
    check(high - low <= (initial["hi"] - initial["lo"]) / (1 << len(steps)), "finite width bound")
    return chosen


def audit_square(root, rad):
    check(type(root) is dict and set(root) == {
        "radicand", "scale_bits", "scaled_numerator", "denominator", "floor",
        "floor_square_times_denominator", "next_square_times_denominator", "exact", "interval"},
        "root witness fields")
    k = integer(root["floor"])
    scaled = rad.numerator * SCALE * SCALE
    denominator = rad.denominator
    check(rad >= 1 and k >= 0, "positive final risk square root")
    low_square, high_square = k*k*denominator, (k+1)*(k+1)*denominator
    check(low_square <= scaled < high_square, "canonical Q96 rational square inequalities")
    exactly = low_square == scaled
    low, high = Q(k, SCALE), Q(k if exactly else k+1, SCALE)
    expected = {"radicand": rad, "scale_bits": 96, "scaled_numerator": str(scaled),
                "denominator": str(denominator), "floor": str(k),
                "floor_square_times_denominator": str(low_square),
                "next_square_times_denominator": str(high_square), "exact": exactly,
                "interval": {"lo": low, "hi": high}}
    check(exact(root, wire(expected)), "complete original operand/root witness")
    return low, high


def audit_final(saved, c, M, m, a, eta):
    check(all(v >= 0 for v in a) and sum(a, Q(0)) == 1, "original feasible shares")
    z, variance = actual_z_and_variance(c, M, m, a)
    lo, hi = audit_square(saved["root"], 1 + variance)
    reward = dot(c["r"], a)
    quadratic = sum((c["R"][i]*a[i]*a[i] for i in range(4)), Q(0))
    base = reward - quadratic/2
    value = {"lo": base-c["beta"]*(hi-1), "hi": base-c["beta"]*(lo-1)}
    gradient = []
    for i in range(4):
        y = sum((c["L"][k][i] * z[k] for k in range(len(z))), Q(0))
        endpoints = (c["beta"]*y/hi, c["beta"]*y/lo)
        center = c["r"][i] - c["R"][i]*a[i]
        gradient.append({"lo": center-max(endpoints), "hi": center-min(endpoints)})
    gap_raw = max(g["hi"] for g in gradient) - sum((a[i]*gradient[i]["lo"] for i in range(4)), Q(0))
    gap = max(Q(0), gap_raw)
    expected = {"weights": a, "z": z, "variance": variance, "root": saved["root"],
                "linear_reward": reward, "quadratic_form": quadratic, "nonrisk_value": base,
                "value_interval": value, "gradient_intervals": gradient,
                "gap_upper_before_nonnegative_max": gap_raw, "gap_upper": gap, "eta": eta,
                "distance_squared_upper": 2*gap/eta}
    check(exact(saved, wire(expected)), "full original NDU objective/gradient/gap/distance arithmetic")
    return expected


def verify_registered(input_bytes, read, file_names):
    """Read complete saved originals; no QP solve, bisection oracle call or root solve."""
    cases, target = inputs(input_bytes)
    check(type(file_names) is list and all(type(x) is str for x in file_names)
          and len(file_names) == len(set(file_names)) <= 210, "finite unique success namespace")
    consumed, total, summaries = [], 0, []
    qp_count = support_count = root_count = reported_qp_ops = 0
    def whole(name, cap=FILE_CAP, canonical_required=True):
        nonlocal total
        check(name not in consumed, "one full read per member")
        raw = read(name)
        data = parse(raw, cap, canonical_required)
        total += len(raw)
        check(total <= TOTAL_CAP, "whole raw byte cap")
        consumed.append(name)
        return data, {"path": name, "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}, raw
    original, descriptor, original_bytes = whole("INPUT.original.json", canonical_required=False)
    check(original_bytes == input_bytes, "complete original input copy")
    for case_index, c in enumerate(cases):
        case_name = "cases/c%02d_RESULT.json" % case_index
        saved, case_pin, raw_case = whole(case_name, 256*1024)
        check(type(saved) is dict and set(saved) == {
            "schema", "case_id", "M", "m", "vertex_variances", "Vmax", "eta", "target",
            "tau_trace", "bisection_steps", "initial_bracket", "final_bracket",
            "selected_qp_index", "termination", "candidate", "uniform", "candidate_minus_uniform",
            "status", "registered_expected_weights", "registered_expected_value"}, "case keys")
        M, m, vmax, vertices = setup(c)
        eta = min(c["R"])
        for key, value in (("schema", "ndu.scalar-simplex.case.v1"), ("case_id", c["id"]),
                           ("M", M), ("m", m), ("Vmax", vmax), ("vertex_variances", vertices),
                           ("eta", eta), ("target", target)):
            check(exact(saved[key], wire(value)), "case input/source matrix identity: " + key)
        trace = saved["tau_trace"]
        check(type(trace) is list and 1 <= len(trace) <= 67, "tau count")
        qs, expected_trace = [], []
        for index, item in enumerate(trace):
            name = "cases/c%02d_qp_%03d.json" % (case_index, index)
            data, tau_pin, raw_tau = whole(name)
            row = audit_tau(data, c, M, m, index)
            expected_trace.append({"index": index, "phase": row["phase"], "tau": row["tau"],
                                   "sign": row["sign"], "file": tau_pin})
            qs.append(row)
            qp_count += 1
            support_count += 15
            reported_qp_ops += row["fraction_operations"]
        check(exact(trace, wire(expected_trace)), "complete trace pins and selected numeric relations")
        chosen = audit_search(c, vmax, saved, qs)
        candidate = audit_final(saved["candidate"], c, M, m, chosen["weights"], eta)
        uniform = audit_final(saved["uniform"], c, M, m, (Q(1,4),)*4, eta)
        root_count += 2
        gain = {"lo": candidate["value_interval"]["lo"]-uniform["value_interval"]["hi"],
                "hi": candidate["value_interval"]["hi"]-uniform["value_interval"]["lo"]}
        status = "GAP_TARGET_MET" if candidate["gap_upper"] <= target else "BUDGET_HOLD"
        if c["expected_weights"] is not None:
            check(chosen["weights"] == c["expected_weights"], "registered analytic weights")
        if c["expected_value"] is not None:
            check(candidate["value_interval"] == {"lo": c["expected_value"], "hi": c["expected_value"]},
                  "registered exact analytic objective")
        for key, value in (("candidate_minus_uniform", gain), ("status", status),
                           ("registered_expected_weights", c["expected_weights"]),
                           ("registered_expected_value", c["expected_value"])):
            check(exact(saved[key], wire(value)), "final expected/gap/status join")
        summaries.append({"case_id": c["id"], "file": case_pin, "status": status,
                          "weights": chosen["weights"], "gap_upper": candidate["gap_upper"],
                          "distance_squared_upper": candidate["distance_squared_upper"],
                          "value_interval": candidate["value_interval"],
                          "candidate_minus_uniform": gain, "qp_count": len(trace)})
    before_bytes = total
    before_files = len(consumed)
    final, final_pin, final_raw = whole("RESULT.json", 256*1024)
    count = final["counts"]
    check(type(count) is dict and set(count) == {
        "fraction_operations", "qp_evaluations", "support_systems", "integer_isqrt_calls"},
        "complete counts keys")
    arithmetic = count["fraction_operations"]
    check(type(arithmetic) is int and reported_qp_ops <= arithmetic <= min(2000000, reported_qp_ops+5000),
          "reported arithmetic counter source-bound cap; not an independent recomputation")
    check(qp_count <= 203 and support_count <= 3045 and root_count == 10, "registered whole call caps")
    expected = {"schema": "ndu.scalar-simplex.result.v1", "input_sha256": INPUT_SHA256,
                "operator": "r.a-0.5*a.R.a-beta*(sqrt(1+norm(z0+L.a)^2)-1)",
                "feasible_set": "bare_simplex_only", "R_scope": "strictly_positive_diagonal",
                "cases": summaries,
                "counts": {"fraction_operations": arithmetic, "qp_evaluations": qp_count,
                           "support_systems": support_count, "integer_isqrt_calls": root_count},
                "status": "ALL_GAP_TARGETS_MET" if all(x["status"] == "GAP_TARGET_MET" for x in summaries)
                          else "BUDGET_HOLD",
                "retained_before_result": {"files": before_files, "charged_bytes": before_bytes,
                                           "reservation_refunds": 0},
                "new_model_native_codec_calls": 0, "external_lifecycle": None}
    check(exact(final, wire(expected)), "complete root RESULT/own objectives/counts/retention")
    check(set(consumed) == set(file_names), "no extra or missing mathematical originals")
    return {"schema": "ndu.scalar-simplex.saved-verification.v1", "status": "VERIFIED_SAVED_ARITHMETIC",
            "optimization_status": final["status"],
            "all_registered_gaps_meet_target": final["status"] == "ALL_GAP_TARGETS_MET",
            "input_sha256": INPUT_SHA256, "result_pin": final_pin,
            "output_files": len(consumed), "output_bytes": total, "case_summaries": wire(summaries),
            "all_support_linear_original_equations_checked": True,
            "all_support_KKT_and_unique_full_weights_checked": True,
            "all_exact_search_signs_and_brackets_checked": True,
            "all_Q96_integer_square_inequalities_checked": True,
            "all_original_F_gradient_gap_distance_uniform_relations_checked": True,
            "reported_fraction_operation_count_bound_checked": True,
            "reported_fraction_operation_count_recomputed": False,
            "new_QP_solves": 0, "new_root_solves": 0, "producer_imported": False,
            "source_or_H_lifecycle_admission": False}

