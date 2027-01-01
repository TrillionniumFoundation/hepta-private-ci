"""Exact finite shared-patch reference. No imports of models, numerical libraries or owners."""
from fractions import Fraction
from hashlib import sha256
from itertools import combinations
import json
import re

PROBLEM_SCHEMA = "pft.shared-reduced-margin.problem.v1"
CERT_SCHEMA = "pft.shared-reduced-margin.certificate.v1"
RESULT_SCHEMA = "pft.shared-reduced-margin.result.v1"
MAX_DIM, MAX_ROWS, MAX_ANCHORS, MAX_VOCAB = 4, 3, 3, 8
MAX_CONSTRAINTS = 9
INPUT_BITS, ARITH_BITS, MAX_WORK = 128, 4096, 8000000
PROBLEM_BYTES, CERT_BYTES, RESULT_BYTES = 65536, 131072, 131072
MAX_NODES, MAX_DEPTH = 4096, 12
SCALE, DOMAIN = 65536, 256
SCORE_SEMANTICS = "RAW_LINEAR_LOGITS_TAU1_UNCHANGED_BIAS"
ZERO, ONE = Fraction(0), Fraction(1)


class InputRejected(ValueError):
    pass


class NotEstablished(RuntimeError):
    pass


def require(ok, code):
    if not ok:
        raise InputRejected(code)


def canonical(value):
    return (json.dumps(value, sort_keys=True, ensure_ascii=True,
                       allow_nan=False, separators=(",", ":")) + "\n").encode("ascii")


def pair(value):
    return [str(value.numerator), str(value.denominator)]


class Work:
    """Counts explicit arithmetic/comparison calls, not gcd or Python machine steps."""
    def __init__(self, trace, api):
        require(type(trace) is dict and not trace, "EMPTY_TRACE_REQUIRED")
        self.t = trace
        trace.update(api=api, entered=1, status="entered", completed=0,
                     attempted=0, admitted=0, returned=0, validated=0,
                     work_cap=MAX_WORK, canonical_bit_cap=ARITH_BITS,
                     max_canonical_bits=0, counts={}, metadata_nodes=0,
                     active_subsets_attempted=0, farkas_subsets_attempted=0,
                     linear_systems_attempted=0, linear_systems_returned=0,
                     dependent_or_inconsistent_systems=0,
                     candidate_checks=0, full_margin_comparisons=0)

    def observe(self, value):
        if type(value) is Fraction:
            bits = max(abs(value.numerator).bit_length(), value.denominator.bit_length())
        elif type(value) is int:
            bits = abs(value).bit_length()
        elif type(value) is tuple:
            for item in value:
                self.observe(item)
            return
        else:
            return
        self.t["max_canonical_bits"] = max(self.t["max_canonical_bits"], bits)
        if bits > ARITH_BITS:
            raise NotEstablished("ARITHMETIC_BIT_CAP")

    def op(self, kind, a, b=None):
        self.t["attempted"] += 1
        if self.t["admitted"] >= MAX_WORK:
            raise NotEstablished("ARITHMETIC_WORK_CAP")
        self.t["admitted"] += 1
        self.t["counts"][kind] = self.t["counts"].get(kind, 0) + 1
        if kind == "add":
            value = a + b
        elif kind == "sub":
            value = a - b
        elif kind == "mul":
            value = a * b
        elif kind == "div":
            if b == 0:
                raise NotEstablished("INTERNAL_ZERO_DIVISOR")
            value = a / b
        elif kind == "eq":
            value = a == b
        elif kind == "lt":
            value = a < b
        elif kind == "gt":
            value = a > b
        elif kind == "fraction":
            value = Fraction(a, b)
        elif kind == "int_abs":
            value = abs(a)
        elif kind == "int_divmod":
            value = divmod(a, b)
        elif kind == "int_and":
            value = a & b
        else:
            raise NotEstablished("INTERNAL_OPERATION")
        self.t["returned"] += 1
        self.observe(value)
        self.t["validated"] += 1
        return value

    def dot(self, left, right):
        total = ZERO
        for a, b in zip(left, right):
            total = self.op("add", total, self.op("mul", a, b))
        return total


def json_document(raw, cap, work):
    require(type(raw) is bytes and 0 < len(raw) <= cap, "RAW_BYTES")
    try:
        text = raw.decode("ascii")
    except UnicodeDecodeError:
        raise InputRejected("ASCII_JSON")
    depth, quoted, escaped = 0, False, False
    for ch in text:
        if quoted:
            if escaped:
                escaped = False
            elif ch == "\\":
                escaped = True
            elif ch == '"':
                quoted = False
        elif ch == '"':
            quoted = True
        elif ch in "[{":
            depth += 1
            require(depth <= MAX_DEPTH, "JSON_DEPTH")
        elif ch in "]}":
            depth -= 1
    def reject_number(_):
        raise InputRejected("JSON_FLOAT_OR_NONFINITE")
    def parse_integer(s):
        require(len(s) <= 11, "JSON_INTEGER")
        value = int(s)
        require(-(1 << 31) <= value < (1 << 31), "JSON_INTEGER")
        return value
    def unique(items):
        result = {}
        for key, value in items:
            require(key not in result, "DUPLICATE_KEY")
            result[key] = value
        return result
    try:
        value = json.loads(text, object_pairs_hook=unique, parse_int=parse_integer,
                           parse_float=reject_number, parse_constant=reject_number)
    except (ValueError, RecursionError) as error:
        if isinstance(error, InputRejected):
            raise
        raise InputRejected("JSON_SYNTAX")
    stack = [(value, 0)]
    nodes = 0
    while stack:
        item, level = stack.pop()
        nodes += 1
        require(nodes <= MAX_NODES and level <= MAX_DEPTH, "JSON_WORK_CAP")
        if type(item) is dict:
            require(all(type(k) is str and k.isascii() and len(k) <= 64 for k in item),
                    "JSON_KEY")
            stack.extend((v, level + 1) for v in item.values())
        elif type(item) is list:
            stack.extend((v, level + 1) for v in item)
        elif type(item) is str:
            require(item.isascii() and len(item) <= 2500, "JSON_STRING")
        else:
            require(type(item) in (int, bool, type(None)), "JSON_TYPE")
    work.t["metadata_nodes"] += nodes
    return value


def fields(value, names, code):
    require(type(value) is dict and set(value) == set(names), code)


def integer(value, low, high, code):
    require(type(value) is int and low <= value <= high, code)
    return value


def rational(value, work, bits=INPUT_BITS):
    require(type(value) is list and len(value) == 2, "RATIONAL_PAIR")
    n, d = value
    require(type(n) is str and type(d) is str
            and re.fullmatch(r"0|-?[1-9][0-9]*", n) is not None
            and re.fullmatch(r"[1-9][0-9]*", d) is not None, "RATIONAL_DECIMAL")
    limit_digits = (bits * 30103) // 100000 + 2
    require(len(n.lstrip("-")) <= limit_digits and len(d) <= limit_digits,
            "RATIONAL_INPUT_BITS")
    numerator, denominator = int(n), int(d)
    require(abs(numerator).bit_length() <= bits and denominator.bit_length() <= bits,
            "RATIONAL_INPUT_BITS")
    result = work.op("fraction", numerator, denominator)
    require(result.numerator == numerator and result.denominator == denominator,
            "RATIONAL_CANONICAL")
    return result


def q16(value, work):
    require(not work.op("gt", work.op("int_abs", value), Fraction(DOMAIN)),
            "HIDDEN_DOMAIN")
    scaled = work.op("mul", value, Fraction(SCALE))
    magnitude = work.op("int_abs", scaled.numerator)
    quotient, remainder = work.op("int_divmod", magnitude, scaled.denominator)
    twice = work.op("mul", remainder, 2)
    if work.op("gt", twice, scaled.denominator) or (
            work.op("eq", twice, scaled.denominator)
            and work.op("int_and", quotient, 1) == 1):
        quotient = work.op("add", quotient, 1)
    return work.op("sub", 0, quotient) if scaled.numerator < 0 else quotient


def read_problem(raw, work):
    obj = json_document(raw, PROBLEM_BYTES, work)
    require(canonical(obj) == raw, "PROBLEM_JSON_CANONICAL")
    fields(obj, ("schema", "binding", "dimension", "vocabulary_size",
                 "editable_rows", "group_key", "anchors"), "PROBLEM_FIELDS")
    require(obj["schema"] == PROBLEM_SCHEMA, "PROBLEM_SCHEMA")
    binding = obj["binding"]
    digest_names = ("context_sha256", "model_sha256", "body_sha256",
                    "parent_head_sha256", "router_sha256")
    fields(binding, digest_names + ("score_semantics", "generation"), "BINDING_FIELDS")
    for name in digest_names:
        require(type(binding[name]) is str
                and re.fullmatch(r"[0-9a-f]{64}", binding[name]) is not None, "BINDING_DIGEST")
    require(binding["score_semantics"] == SCORE_SEMANTICS, "SCORE_SEMANTICS")
    generation = binding["generation"]
    require(type(generation) is str and re.fullmatch(r"0|[1-9][0-9]*", generation) is not None
            and len(generation) <= 20 and int(generation) < (1 << 64), "GENERATION")
    d = integer(obj["dimension"], 1, MAX_DIM, "DIMENSION")
    v = integer(obj["vocabulary_size"], 2, MAX_VOCAB, "VOCABULARY")
    editable = obj["editable_rows"]
    require(type(editable) is list and 1 <= len(editable) <= min(MAX_ROWS, v),
            "EDITABLE_ROWS")
    for row in editable:
        integer(row, 0, v - 1, "EDITABLE_ROW_TYPE")
    require(editable == sorted(set(editable)), "EDITABLE_ROW_ORDER")
    key = obj["group_key"]
    require(type(key) is list and len(key) == d, "GROUP_KEY_SHAPE")
    key = tuple(integer(x, -(1 << 24), 1 << 24, "GROUP_KEY_TYPE") for x in key)
    anchors = obj["anchors"]
    require(type(anchors) is list and 1 <= len(anchors) <= MAX_ANCHORS, "ANCHOR_COUNT")
    parsed, names = [], set()
    for anchor in anchors:
        fields(anchor, ("id", "hidden", "parent_logits", "target", "margin"), "ANCHOR_FIELDS")
        name = anchor["id"]
        require(type(name) is str and re.fullmatch(r"[A-Za-z0-9_-]{1,48}", name) is not None
                and name not in names, "ANCHOR_ID")
        names.add(name)
        require(type(anchor["hidden"]) is list and len(anchor["hidden"]) == d, "HIDDEN_SHAPE")
        require(type(anchor["parent_logits"]) is list and len(anchor["parent_logits"]) == v,
                "FULL_VOCAB_SHAPE")
        h = tuple(rational(x, work) for x in anchor["hidden"])
        z = tuple(rational(x, work) for x in anchor["parent_logits"])
        target = integer(anchor["target"], 0, v - 1, "TARGET")
        margin = rational(anchor["margin"], work)
        require(work.op("gt", margin, ZERO), "MARGIN_POSITIVE")
        require(tuple(q16(x, work) for x in h) == key, "GROUP_KEY_MISMATCH")
        for earlier in parsed:
            require(h != earlier["h"] or z == earlier["z"], "SAME_HIDDEN_PARENT_MISMATCH")
        parsed.append({"id": name, "h": h, "z": z, "target": target, "margin": margin})
    return {"sha256": sha256(raw).hexdigest(), "binding": binding, "d": d, "v": v,
            "J": tuple(editable), "key": key, "anchors": tuple(parsed)}


def reduction(problem, work):
    """At most q rows per anchor; outside-target conflicts are immutable."""
    q, d, v = len(problem["J"]), problem["d"], problem["v"]
    position = {global_row: local for local, global_row in enumerate(problem["J"])}
    outside = tuple(j for j in range(v) if j not in position)
    rows, bounds, labels = [], [], []

    def append(anchor_index, r, competitor):
        anchor = problem["anchors"][anchor_index]
        row = tuple(work.op("mul", Fraction(coefficient), h)
                    for coefficient in r for h in anchor["h"])
        bound = work.op("add", anchor["margin"],
                        work.op("sub", anchor["z"][competitor],
                                anchor["z"][anchor["target"]]))
        rows.append(row)
        bounds.append(bound)
        labels.append({"anchor": anchor_index, "competitor": competitor, "r": tuple(r)})

    for index, anchor in enumerate(problem["anchors"]):
        target = anchor["target"]
        if target in position:
            for other in problem["J"]:
                if other == target:
                    continue
                r = [0] * q
                r[position[target]], r[position[other]] = 1, -1
                append(index, r, other)
            if outside:
                maximum = outside[0]
                for other in outside[1:]:
                    if work.op("gt", anchor["z"][other], anchor["z"][maximum]):
                        maximum = other
                r = [0] * q
                r[position[target]] = 1
                append(index, r, maximum)
        else:
            for other in outside:
                if other == target:
                    continue
                gap = work.op("sub", anchor["z"][target], anchor["z"][other])
                if work.op("lt", gap, anchor["margin"]):
                    return tuple(rows), tuple(bounds), tuple(labels), (index, other)
            for other in problem["J"]:
                r = [0] * q
                r[position[other]] = -1
                append(index, r, other)
    if len(rows) > MAX_CONSTRAINTS or any(len(row) != q * d for row in rows):
        raise NotEstablished("INTERNAL_REDUCTION_SHAPE")
    return tuple(rows), tuple(bounds), tuple(labels), None


def structured_gram(problem, labels, work):
    result = []
    for left in labels:
        line = []
        for right in labels:
            channels = work.dot(tuple(Fraction(x) for x in left["r"]),
                                tuple(Fraction(x) for x in right["r"]))
            hidden = work.dot(problem["anchors"][left["anchor"]]["h"],
                              problem["anchors"][right["anchor"]]["h"])
            line.append(work.op("mul", channels, hidden))
        result.append(tuple(line))
    return tuple(result)


def full_column_solve(matrix, rhs, work):
    """Exact full-column-rank solve; dependent or inconsistent returns None."""
    work.t["linear_systems_attempted"] += 1
    r, c = len(matrix), len(matrix[0]) if matrix else 0
    if not (1 <= c <= MAX_CONSTRAINTS and c <= r <= MAX_ROWS * MAX_DIM + 1
            and len(rhs) == r and all(len(row) == c for row in matrix)):
        raise NotEstablished("INTERNAL_LINEAR_SHAPE")
    a = [list(row) + [value] for row, value in zip(matrix, rhs)]

    def no_solution():
        work.t["linear_systems_returned"] += 1
        work.t["dependent_or_inconsistent_systems"] += 1
        return None

    for col in range(c):
        pivot = None
        for row in range(col, r):
            if not work.op("eq", a[row][col], ZERO):
                pivot = row
                break
        if pivot is None:
            return no_solution()
        a[col], a[pivot] = a[pivot], a[col]
        divisor = a[col][col]
        for j in range(c + 1):
            a[col][j] = work.op("div", a[col][j], divisor)
        for row in range(r):
            if row == col:
                continue
            factor = a[row][col]
            if work.op("eq", factor, ZERO):
                continue
            for j in range(c + 1):
                a[row][j] = work.op("sub", a[row][j],
                                      work.op("mul", factor, a[col][j]))
    for row in range(c, r):
        if not work.op("eq", a[row][c], ZERO):
            return no_solution()
    solution = tuple(a[col][c] for col in range(c))
    for row, value in zip(matrix, rhs):
        if not work.op("eq", work.dot(row, solution), value):
            raise NotEstablished("INTERNAL_LINEAR_RECHECK")
    work.t["linear_systems_returned"] += 1
    return solution


def transpose_action(rows, multiplier, dimension, work):
    answer = []
    for column in range(dimension):
        total = ZERO
        for row, lam in zip(rows, multiplier):
            total = work.op("add", total, work.op("mul", row[column], lam))
        answer.append(total)
    return tuple(answer)


def all_full_margins(problem, delta, work):
    q, d = len(problem["J"]), problem["d"]
    position = {global_row: local for local, global_row in enumerate(problem["J"])}
    for anchor in problem["anchors"]:
        scores = list(anchor["z"])
        for global_row, local in position.items():
            change = work.dot(delta[local * d:(local + 1) * d], anchor["h"])
            scores[global_row] = work.op("add", scores[global_row], change)
        for other in range(problem["v"]):
            if other == anchor["target"]:
                continue
            work.t["full_margin_comparisons"] += 1
            gap = work.op("sub", scores[anchor["target"]], scores[other])
            if work.op("lt", gap, anchor["margin"]):
                return False
    return len(delta) == q * d


def check_kkt(rows, bounds, delta, multiplier, work):
    work.t["candidate_checks"] += 1
    if len(rows) != len(multiplier) or len(bounds) != len(rows):
        raise NotEstablished("INTERNAL_KKT_SHAPE")
    for lam in multiplier:
        if work.op("lt", lam, ZERO):
            return False
    for row, bound, lam in zip(rows, bounds, multiplier):
        slack = work.op("sub", work.dot(row, delta), bound)
        if work.op("lt", slack, ZERO):
            return False
        if not work.op("eq", work.op("mul", lam, slack), ZERO):
            return False
    stationarity = transpose_action(rows, multiplier, len(delta), work)
    return all(work.op("eq", x, y) for x, y in zip(delta, stationarity))


def check_farkas(rows, bounds, multiplier, dimension, work):
    if len(multiplier) != len(rows):
        raise NotEstablished("INTERNAL_FARKAS_SHAPE")
    if any(work.op("lt", lam, ZERO) for lam in multiplier):
        return False
    if not all(work.op("eq", value, ZERO)
               for value in transpose_action(rows, multiplier, dimension, work)):
        return False
    return work.op("eq", work.dot(bounds, multiplier), ONE)


def certificate_base(problem, kind):
    return {"schema": CERT_SCHEMA, "problem_sha256": problem["sha256"], "kind": kind}


def kkt_certificate(problem, delta, multiplier, work):
    cert = certificate_base(problem, "feasible_kkt")
    d, q = problem["d"], len(problem["J"])
    cert.update(delta=[[pair(x) for x in delta[row * d:(row + 1) * d]]
                       for row in range(q)],
                multiplier=[pair(x) for x in multiplier],
                half_norm=pair(work.op("div", work.dot(delta, delta), Fraction(2))))
    return cert


def solve_exact(problem, work):
    rows, bounds, labels, conflict = reduction(problem, work)
    if conflict is not None:
        cert = certificate_base(problem, "outside_conflict")
        cert.update(anchor_index=conflict[0], competitor=conflict[1])
        return "infeasible", cert, len(rows)
    m, n = len(rows), len(problem["J"]) * problem["d"]
    zero_delta, zero_lam = (ZERO,) * n, (ZERO,) * m
    work.t["active_subsets_attempted"] += 1
    if check_kkt(rows, bounds, zero_delta, zero_lam, work):
        if not all_full_margins(problem, zero_delta, work):
            raise NotEstablished("INTERNAL_FULL_MARGIN")
        return "feasible", kkt_certificate(problem, zero_delta, zero_lam, work), m
    gram = structured_gram(problem, labels, work)
    for size in range(1, min(m, n) + 1):
        for subset in combinations(range(m), size):
            work.t["active_subsets_attempted"] += 1
            matrix = tuple(tuple(gram[i][j] for j in subset) for i in subset)
            small = full_column_solve(matrix, tuple(bounds[i] for i in subset), work)
            if small is None or any(work.op("lt", value, ZERO) for value in small):
                continue
            multiplier = [ZERO] * m
            for i, value in zip(subset, small):
                multiplier[i] = value
            multiplier = tuple(multiplier)
            delta = transpose_action(rows, multiplier, n, work)
            if not check_kkt(rows, bounds, delta, multiplier, work):
                continue
            if not all_full_margins(problem, delta, work):
                raise NotEstablished("INTERNAL_FULL_MARGIN")
            return "feasible", kkt_certificate(problem, delta, multiplier, work), m
    for size in range(1, min(m, n + 1) + 1):
        for subset in combinations(range(m), size):
            work.t["farkas_subsets_attempted"] += 1
            matrix = tuple(tuple(rows[i][column] for i in subset) for column in range(n))
            matrix += (tuple(bounds[i] for i in subset),)
            small = full_column_solve(matrix, (ZERO,) * n + (ONE,), work)
            if small is None or any(work.op("lt", value, ZERO) for value in small):
                continue
            multiplier = [ZERO] * m
            for i, value in zip(subset, small):
                multiplier[i] = value
            multiplier = tuple(multiplier)
            if not check_farkas(rows, bounds, multiplier, n, work):
                raise NotEstablished("INTERNAL_FARKAS_RECHECK")
            cert = certificate_base(problem, "farkas")
            cert["multiplier"] = [pair(x) for x in multiplier]
            return "infeasible", cert, m
    raise NotEstablished("NO_VERIFIED_WITNESS")


def verify_exact(problem, certificate_raw, work):
    cert = json_document(certificate_raw, CERT_BYTES, work)
    require(canonical(cert) == certificate_raw, "CERTIFICATE_JSON_CANONICAL")
    require(type(cert) is dict and type(cert.get("kind")) is str, "CERTIFICATE_FIELDS")
    common = ("schema", "problem_sha256", "kind")
    kind = cert["kind"]
    if kind == "feasible_kkt":
        fields(cert, common + ("delta", "multiplier", "half_norm"), "CERTIFICATE_FIELDS")
    elif kind == "farkas":
        fields(cert, common + ("multiplier",), "CERTIFICATE_FIELDS")
    elif kind == "outside_conflict":
        fields(cert, common + ("anchor_index", "competitor"), "CERTIFICATE_FIELDS")
    else:
        raise InputRejected("CERTIFICATE_KIND")
    require(cert["schema"] == CERT_SCHEMA, "CERTIFICATE_SCHEMA")
    require(cert["problem_sha256"] == problem["sha256"], "CERTIFICATE_PROBLEM_PIN")
    rows, bounds, labels, conflict = reduction(problem, work)
    q, d = len(problem["J"]), problem["d"]
    if kind == "outside_conflict":
        index = integer(cert["anchor_index"], 0, len(problem["anchors"]) - 1,
                        "CERTIFICATE_ANCHOR")
        other = integer(cert["competitor"], 0, problem["v"] - 1,
                        "CERTIFICATE_COMPETITOR")
        anchor = problem["anchors"][index]
        require(anchor["target"] not in problem["J"]
                and other not in problem["J"] and other != anchor["target"],
                "OUTSIDE_CONFLICT_SCOPE")
        gap = work.op("sub", anchor["z"][anchor["target"]], anchor["z"][other])
        require(work.op("lt", gap, anchor["margin"]), "OUTSIDE_CONFLICT_NOT_VIOLATED")
        return "infeasible"
    require(conflict is None, "UNHANDLED_OUTSIDE_CONFLICT")
    require(type(cert["multiplier"]) is list
            and len(cert["multiplier"]) == len(rows), "MULTIPLIER_SHAPE")
    multiplier = tuple(rational(x, work, ARITH_BITS) for x in cert["multiplier"])
    if kind == "farkas":
        require(check_farkas(rows, bounds, multiplier, q * d, work), "FARKAS_NOT_VALID")
        return "infeasible"
    require(type(cert["delta"]) is list and len(cert["delta"]) == q
            and all(type(row) is list and len(row) == d for row in cert["delta"]),
            "DELTA_SHAPE")
    delta = tuple(rational(x, work, ARITH_BITS) for row in cert["delta"] for x in row)
    half_norm = rational(cert["half_norm"], work, ARITH_BITS)
    require(check_kkt(rows, bounds, delta, multiplier, work), "KKT_NOT_VALID")
    expected = work.op("div", work.dot(delta, delta), Fraction(2))
    require(work.op("eq", half_norm, expected), "HALF_NORM_NOT_VALID")
    require(all_full_margins(problem, delta, work), "FULL_VOCAB_MARGIN_NOT_VALID")
    return "feasible"


def scope_record():
    return {
        "exact_for_supplied_rational_problem": True,
        "fixed_body_and_parent_semantics_are_external_assumptions": True,
        "all_full_vocabulary_constraints_checked_for_feasible_result": True,
        "same_q16_key_checked_for_supplied_rational_hidden": True,
        "actual_model_or_source_ancestry_verified": False,
        "stored_float32_or_native_margin_verified": False,
        "production_router_or_owner_called": False,
        "historical_weights_identified": False,
        "scalable_or_measured_speed_claim": False,
    }


def finish_result(result, trace):
    encoded = canonical(result)
    if len(encoded) > RESULT_BYTES:
        raise NotEstablished("RESULT_BYTE_CAP")
    trace["result_bytes"] = len(encoded)
    trace["status"] = result["status"]
    trace["completed"] = 1
    return result


def solve_group(problem_raw, trace):
    work = Work(trace, "solve_group")
    problem = None
    try:
        problem = read_problem(problem_raw, work)
        status, cert, count = solve_exact(problem, work)
        result = {
            "schema": RESULT_SCHEMA,
            "status": status,
            "problem_sha256": problem["sha256"],
            "dimension": problem["d"],
            "editable_count": len(problem["J"]),
            "anchor_count": len(problem["anchors"]),
            "reduced_rows_constructed_before_conclusion": count,
            "certificate": cert,
            "scope": scope_record(),
        }
        return finish_result(result, trace)
    except NotEstablished as error:
        trace["bounded_failure"] = str(error)
        result = {
            "schema": RESULT_SCHEMA,
            "status": "not_established",
            "problem_sha256": None if problem is None else problem["sha256"],
            "reason": str(error),
            "certificate": None,
            "scope": {
                "mathematical_feasibility_or_infeasibility_established": False,
                "native_or_model_claim": False,
            },
        }
        return finish_result(result, trace)
    except InputRejected as error:
        trace.update(status="rejected", error_type=type(error).__name__, error=str(error))
        raise
    except Exception as error:
        trace.update(status="failed", error_type=type(error).__name__)
        raise


def verify_group(problem_raw, certificate_raw, trace):
    work = Work(trace, "verify_group")
    problem = None
    try:
        problem = read_problem(problem_raw, work)
        conclusion = verify_exact(problem, certificate_raw, work)
        return finish_result({
            "schema": RESULT_SCHEMA,
            "status": "verified",
            "conclusion": conclusion,
            "problem_sha256": problem["sha256"],
            "certificate_sha256": sha256(certificate_raw).hexdigest(),
            "scope": scope_record(),
        }, trace)
    except NotEstablished as error:
        trace["bounded_failure"] = str(error)
        return finish_result({
            "schema": RESULT_SCHEMA,
            "status": "not_established",
            "problem_sha256": None if problem is None else problem["sha256"],
            "reason": str(error),
            "scope": {"verification_completed": False, "native_or_model_claim": False},
        }, trace)
    except InputRejected as error:
        trace.update(status="rejected", error_type=type(error).__name__, error=str(error))
        raise
    except Exception as error:
        trace.update(status="failed", error_type=type(error).__name__)
        raise
