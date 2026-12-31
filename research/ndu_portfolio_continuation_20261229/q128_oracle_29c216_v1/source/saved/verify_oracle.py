"""Saved-only Q4 verifier. No producer import, no isqrt, no new root solve."""
from fractions import Fraction
import hashlib
import json
import re

SCALE = 1 << 128
LIMIT = SCALE << 128
MAX_OPERATIONS = 8192
MAX_FILE = 3 * 1024 * 1024
MAX_TOTAL = 144 * 1024 * 1024
INPUT_SHA256 = "5c141e42e468e8ddc73dde52c5b51bdeb3cdd79db1d8edcf52cfb3ad09df0901"
THEORY = "d09c90fadf878ebe46fe1bc393bd2fce89837bb1"
POSITIVITY = "115b006ff244a1fc960443049a5fc3444a7d87e8"
CONTRACT = "c76f2cf94c78097c98bd444b81e77aac9eee6761"
DECIMAL = re.compile(r"0|-?[1-9][0-9]*\Z")


def exact(a, b):
    if type(a) is not type(b):
        return False
    if type(a) is dict:
        return a.keys() == b.keys() and all(exact(a[k], b[k]) for k in a)
    if type(a) is list:
        return len(a) == len(b) and all(exact(x, y) for x, y in zip(a, b))
    return a == b


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def integer(text, bits=512):
    require(type(text) is str and len(text) <= 160 and DECIMAL.fullmatch(text), "integer wire")
    x = int(text)
    require(abs(x).bit_length() <= bits, "integer word cap")
    return x


def rational(pair, bits=512):
    require(type(pair) is list and len(pair) == 2, "rational shape")
    n, d = integer(pair[0], bits), integer(pair[1], bits)
    require(d > 0, "positive denominator")
    q = Fraction(n, d)
    require([str(q.numerator), str(q.denominator)] == pair, "reduced rational wire")
    return q


def qwire(q):
    return [str(q.numerator), str(q.denominator)]


def iwire(i):
    return {"lo": qwire(i[0]), "hi": qwire(i[1])}


def iwread(i):
    require(type(i) is dict and set(i) == {"lo", "hi"}, "interval wire shape")
    x = rational(i["lo"]), rational(i["hi"])
    require(x[0] <= x[1], "interval order")
    return x


def dumps(x):
    return json.dumps(x, ensure_ascii=True, allow_nan=False,
                      sort_keys=True, separators=(",", ":")).encode("ascii") + b"\n"


def loads(raw):
    require(type(raw) is bytes and len(raw) <= MAX_FILE, "file bytes/cap")
    def pairs(items):
        out = {}
        for key, value in items:
            require(key not in out, "duplicate JSON key")
            out[key] = value
        return out
    def number(s):
        require(len(s) <= 10, "metadata JSON integer cap")
        return int(s)
    def reject(_):
        raise ValueError("No floating/nonfinite JSON numbers")
    return json.loads(raw, object_pairs_hook=pairs, parse_int=number,
                      parse_float=reject, parse_constant=reject)


def round_out(lower, upper):
    require(lower <= upper, "rational interval order")
    a, b = lower * SCALE, upper * SCALE
    return (a.numerator // a.denominator,
            (b.numerator + b.denominator - 1) // b.denominator)


def arithmetic(records):
    require(type(records) is list and 0 < len(records) <= MAX_OPERATIONS, "operation count")
    values = []
    roots = 0
    for seq, rec in enumerate(records):
        require(type(rec) is dict and type(rec.get("seq")) is int and rec["seq"] == seq, "seq")
        kind, args, out = rec.get("op"), rec.get("args"), rec.get("out")
        require(type(kind) is str and type(args) is list, "operation types")
        arities = {"literal": 0, "parameter": 0, "add": 2, "sub": 2, "mul": 2, "div": 2, "meet": 2, "square": 1, "sqrt": 1}
        require(kind in arities and len(args) == arities[kind], "registered operation arity")
        require(all(type(k) is int and 0 <= k < seq for k in args), "operand refs")
        require(type(out) is list and len(out) == 2, "out pair")
        saved = integer(out[0]), integer(out[1])
        require(saved[0] <= saved[1] and max(abs(x) for x in saved) <= LIMIT, "out cap")
        operands = [(Fraction(values[k][0], SCALE), Fraction(values[k][1], SCALE)) for k in args]
        keys = {"seq", "op", "args", "out"}
        expected = None
        if kind == "literal":
            keys |= {"value"}
            require(args == [], "literal operands")
            q = rational(rec.get("value"), 32)
            expected = round_out(q, q)
        elif kind == "parameter":
            keys |= {"name", "lower", "upper"}
            require(args == [] and rec.get("name") in ("theta1", "theta2", "theta3"), "parameter")
            lo, hi = rational(rec.get("lower"), 32), rational(rec.get("upper"), 32)
            require(-1 <= lo <= hi <= 1, "parameter box")
            expected = round_out(lo, hi)
        elif kind in ("add", "sub", "mul", "div", "meet"):
            require(len(args) == 2, "binary operands")
            x, y = operands
            if kind == "add":
                r = x[0] + y[0], x[1] + y[1]
            elif kind == "sub":
                r = x[0] - y[1], x[1] - y[0]
            elif kind == "mul":
                candidates = [a * b for a in x for b in y]
                r = min(candidates), max(candidates)
            elif kind == "div":
                require(not y[0] <= 0 <= y[1], "division nonzero interval")
                candidates = [a / b for a in x for b in y]
                r = min(candidates), max(candidates)
            else:
                r = max(x[0], y[0]), min(x[1], y[1])
            expected = round_out(*r)
        elif kind == "square":
            require(len(args) == 1, "square operand")
            x = operands[0]
            low = Fraction(0) if x[0] <= 0 <= x[1] else min(v * v for v in x)
            expected = round_out(low, max(v * v for v in x))
        elif kind == "sqrt":
            keys |= {"operand", "witnesses"}
            require(len(args) == 1 and operands[0][0] >= 1, "registered positive radicand")
            original = values[args[0]]
            require(exact(rec.get("operand"), [str(x) for x in original]), "root raw operand")
            w = rec.get("witnesses")
            require(type(w) is list and len(w) == 2, "two root witnesses")
            floors, exacts = [], []
            for index, endpoint in enumerate(original):
                item = w[index]
                require(type(item) is dict and set(item) == {
                    "operand_scaled", "radicand_scaled", "floor", "square", "next_square", "exact"}, "root witness keys")
                operand = integer(item["operand_scaled"])
                radicand = integer(item["radicand_scaled"])
                floor = integer(item["floor"])
                square, next_square = integer(item["square"]), integer(item["next_square"])
                require(operand == endpoint and radicand == operand * SCALE, "root scaling")
                require(floor >= 0 and square == floor * floor and next_square == (floor + 1) ** 2, "root saved squares")
                require(square <= radicand < next_square, "root canonical floor enclosure")
                require(type(item["exact"]) is bool and item["exact"] == (square == radicand), "root exact bool")
                floors.append(floor)
                exacts.append(item["exact"])
            expected = floors[0], floors[1] + (0 if exacts[1] else 1)
            roots += 1
        else:
            raise ValueError("unknown interval operation")
        require(set(rec) == keys, "exact operation field set")
        require(saved == expected, "outward rational arithmetic")
        require(len(dumps(rec)) <= (2048 if kind == "sqrt" else 320), "complete record cap")
        values.append(saved)
    require(roots == 6, "all six risk square roots")
    return values


class FormulaTrace:
    """Consume required symbolic relations; never evaluates the oracle."""
    def __init__(self, records):
        self.records = records
        self.at = 0
        self.cache = {}
        self.zero = self.constant(0)
        self.one = self.constant(1)
        self.two = self.constant(2)

    def operation(self, kind, args, extra=None):
        require(self.at < len(self.records), "missing symbolic operation")
        record = self.records[self.at]
        require(record["op"] == kind and exact(record["args"], list(args)), "d09 operation identity/order")
        if extra:
            require(all(exact(record.get(k), v) for k, v in extra.items()), "literal/parameter identity")
        out = self.at
        self.at += 1
        return out

    def constant(self, n, d=1):
        q = Fraction(n, d)
        key = q.numerator, q.denominator
        if key not in self.cache:
            self.cache[key] = self.operation("literal", (), {"value": qwire(q)})
        return self.cache[key]

    def c(self, n, d=1):
        return [self.constant(n, d), self.zero, self.zero, self.zero]

    def parameter(self, name, bounds, active):
        node = self.operation("parameter", (), {"name": name,
            "lower": bounds[0], "upper": bounds[1]})
        return [node, self.one if active else self.zero, self.zero, self.zero]

    def add(self, a, b):
        return [self.operation("add", (x, y)) for x, y in zip(a, b)]

    def sub(self, a, b):
        return [self.operation("sub", (x, y)) for x, y in zip(a, b)]

    def mul(self, a, b):
        c = []
        for power in range(4):
            terms = []
            for i in range(power + 1):
                terms.append(self.operation("mul", (a[i], b[power-i])))
            result = terms[0]
            for i in range(1, len(terms)):
                result = self.operation("add", (result, terms[i]))
            c.append(result)
        return c

    def square(self, a):
        c0 = self.operation("square", (a[0],))
        t = self.operation("mul", (a[0], a[1]))
        c1 = self.operation("mul", (self.two, t))
        t1 = self.operation("square", (a[1],))
        t2 = self.operation("mul", (a[0], a[2]))
        t2 = self.operation("mul", (self.two, t2))
        c2 = self.operation("add", (t1, t2))
        t1 = self.operation("mul", (a[0], a[3]))
        t2 = self.operation("mul", (a[1], a[2]))
        t = self.operation("add", (t1, t2))
        c3 = self.operation("mul", (self.two, t))
        return [c0, c1, c2, c3]

    def scale(self, a, n, d=1):
        c = self.constant(n, d)
        return [self.operation("mul", (x, c)) for x in a]

    def total(self, terms):
        result = terms[0]
        for term in terms[1:]:
            result = self.add(result, term)
        return result

    def meet(self, a, b):
        return [self.operation("meet", (x, y)) for x, y in zip(a, b)]

    def sqrt(self, a):
        b0 = self.operation("sqrt", (a[0],))
        den = self.operation("mul", (self.two, b0))
        b1 = self.operation("div", (a[1], den))
        square = self.operation("square", (b1,))
        rem2 = self.operation("sub", (a[2], square))
        b2 = self.operation("div", (rem2, den))
        term = self.operation("mul", (b1, b2))
        term = self.operation("mul", (self.two, term))
        rem3 = self.operation("sub", (a[3], term))
        b3 = self.operation("div", (rem3, den))
        return [b0, b1, b2, b3]


def expected_formula(program, spec):
    j = program
    theta = [j.parameter("theta%d" % (i+1), spec["bounds"][i],
                         spec["direction"] == i) for i in range(3)]
    unit = j.c(1)
    half = j.c(1, 2)
    fee = j.c(1, 2000)
    k = j.add(j.c(3, 8), j.scale(theta[2], 1, 32))
    ell = j.sub(j.c(1, 8), j.scale(theta[2], 1, 32))
    rows, origins, values = [], [], []

    def row(label, probability, net, closed_m=None, closed_w=None):
        mean_terms = [j.mul(probability[i], net[i]) for i in range(4)]
        m = j.total(mean_terms)
        second_terms = [j.mul(probability[i], j.square(net[i])) for i in range(4)]
        second = j.total(second_terms)
        moment_w = j.sub(second, j.square(m))
        pairs = []
        for i in range(4):
            for kindex in range(i+1, 4):
                delta = j.sub(net[i], net[kindex])
                weights = j.mul(probability[i], probability[kindex])
                square = j.square(delta)
                pairs.append(j.mul(weights, square))
        pair_w = j.total(pairs)
        variance = j.meet(moment_w, pair_w)
        mean = m
        if closed_m is not None:
            mean = j.meet(mean, closed_m)
        if closed_w is not None:
            variance = j.meet(variance, closed_w)
        arg = j.add(unit, j.scale(variance, 4))
        s = j.sqrt(arg)
        g = j.sub(mean, j.scale(j.sub(s, unit), 1, 8))
        rows.append({"label": label, "p": probability, "net": net,
                     "mean_moment": m, "second_moment": second,
                     "variance_moment": moment_w, "variance_pairwise": pair_w,
                     "closed_mean": closed_m, "closed_variance": closed_w,
                     "mean": mean, "variance": variance, "radicand": arg,
                     "sqrt_jet": s, "Gplus_jet": g})
        return g

    def B(label, a, b):
        u = j.scale(ell, 1, 2)
        v = j.scale(k, 1, 2)
        r = j.add(j.add(j.c(3, 16), j.scale(b, 1, 8)),
                  j.scale(theta[1], 1, 128))
        s = j.sub(half, r)
        left = j.mul(j.sub(unit, ell), a)
        right = j.mul(j.sub(unit, k), b)
        cb = j.sub(j.sub(j.scale(j.add(left, right), 1, 2), unit),
                   j.c(1, 1000))
        w = [cb, j.add(cb, u), j.add(cb, v),
             j.sub(j.add(j.add(cb, u), v), fee)]
        cm = j.sub(j.add(cb, j.c(1, 8)), j.scale(r, 1, 2000))
        constant = j.add(j.sub(j.scale(j.mul(u, v), 2), j.c(1, 8000)),
                         j.c(1, 4000000))
        first = j.scale(j.square(j.sub(u, v)), 1, 4)
        linear = j.mul(r, constant)
        sum_terms = j.add(first, linear)
        last = j.scale(j.square(r), 1, 4000000)
        cw = j.sub(sum_terms, last)
        g = row(label, [r, s, s, r], w, cm, cw)
        answer = j.sub(j.scale(g, 4, 5), fee)
        rows[-1]["state"] = {"a": a, "b": b, "k": k, "ell": ell,
                             "u": u, "v": v, "C_B": cb, "r": r}
        rows[-1]["action_value"] = answer
        return answer

    for request in range(2):
        a = j.add(j.c(1, 4) if request == 0 else j.c(1, 2),
                  j.scale(theta[0], 1, 32))
        b = j.sub(j.c(1, 4), j.scale(theta[0], 1, 32))
        a0 = j.mul(j.sub(unit, k), a)
        b0 = j.mul(j.sub(unit, ell), b)
        first = B("x%d/B_after_00" % request, a0, b0)
        reset = B("x%d/B_after_reset" % request, a, b)
        ca = j.sub(j.sub(j.scale(j.add(a0, b0), 1, 2), unit), j.c(1, 1000))
        w = [j.sub(first, fee), j.add(ca, j.scale(k, 1, 2)),
             j.add(ca, j.scale(ell, 1, 2)), j.sub(reset, j.c(3, 2000))]
        r = j.add(j.add(j.c(3, 16), j.scale(a, 1, 8)),
                  j.scale(theta[1], 1, 128))
        s = j.sub(half, r)
        g = row("x%d/A_root" % request, [r, s, s, r], w)
        answer = j.sub(j.scale(g, 4, 5), fee)
        rows[-1]["state"] = {"a": a, "b": b, "a0": a0, "b0": b0,
                             "k": k, "ell": ell, "C_A": ca, "r": r,
                             "B00": first, "Breset": reset}
        rows[-1]["action_value"] = answer
        origins.append({"request": request, "a": a, "b": b, "a0": a0, "b0": b0})
        values.append(answer)
    combined = j.scale(j.add(values[0], values[1]), 1, 2)
    return theta, origins, rows, values, combined


def registered_specs(raw):
    require(type(raw) is bytes and hashlib.sha256(raw).hexdigest() == INPUT_SHA256,
            "complete original input")
    original = loads(raw)
    registry = original["theta_registry"]
    require(type(registry) is list and len(registry) == 13, "13 fixed points")
    result = []
    for index, entry in enumerate(registry):
        theta = [rational(x["q"], 32) for x in entry["theta"]]
        for d in range(3):
            result.append({"id": "point/" + entry["id"] + "/theta" + str(d+1),
                           "path": "cases/p%02d_d%d.json" % (index, d),
                           "kind": "point", "theta_id": entry["id"], "direction": d,
                           "bounds": [[qwire(x), qwire(x)] for x in theta], "epsilon": None})
    for d in range(3):
        for den in (64, 128):
            epsilon = Fraction(1, den)
            bounds = [[["0", "1"], ["0", "1"]] for _ in range(3)]
            bounds[d] = [qwire(-epsilon), qwire(epsilon)]
            result.append({"id": "segment/theta%d/e%d" % (d+1, den),
                           "path": "cases/s_d%d_e%d.json" % (d, den),
                           "kind": "segment", "theta_id": None, "direction": d,
                           "bounds": bounds, "epsilon": qwire(epsilon)})
    return result


def verify_case(raw, expected_spec):
    data = loads(raw)
    require(dumps(data) == raw, "canonical complete case JSON")
    require(type(data) is dict and set(data) == {
        "schema", "input_sha256", "oracle_theory_git", "positivity_git",
        "specification", "scale_bits", "coefficient_convention", "theta_jets",
        "origins", "risk_rows", "request_value_jets", "answer_jet",
        "answer_intervals", "counts", "ledger"}, "complete case keys")
    require(data["schema"] == "ndu.Q4.interval-jet-oracle.case.v1"
            and data["input_sha256"] == INPUT_SHA256
            and data["oracle_theory_git"] == THEORY and data["positivity_git"] == POSITIVITY,
            "fixed source/theory/input identities")
    require(exact(data["specification"], expected_spec), "fixed case specification")
    require(type(data["scale_bits"]) is int and data["scale_bits"] == 128
            and data["coefficient_convention"] == "derivative/factorial", "jet convention")
    saved_values = arithmetic(data["ledger"])
    program = FormulaTrace(data["ledger"])
    theta, origins, rows, requests, answer = expected_formula(program, expected_spec)
    require(program.at == len(data["ledger"]), "all required and no extra symbolic operations")
    for key, value in (("theta_jets", theta), ("origins", origins),
                       ("risk_rows", rows), ("request_value_jets", requests),
                       ("answer_jet", answer)):
        require(exact(data[key], value), "complete formula report: " + key)
    for row in rows:
        for pjet in row["p"]:
            lo = Fraction(saved_values[pjet[0]][0], SCALE)
            require(lo >= Fraction(23, 128), "nominal positive law interval")
        require(Fraction(saved_values[row["radicand"][0]][0], SCALE) >= 1, "sqrt domain")
    intervals = [iwire((Fraction(saved_values[k][0], SCALE),
                       Fraction(saved_values[k][1], SCALE))) for k in answer]
    require(exact(data["answer_intervals"], intervals), "answer interval/node binding")
    counts = {"operations": len(data["ledger"]), "risk_rows": 6,
              "sqrt_interval_calls": 6, "integer_isqrt_calls": 12}
    require(exact(data["counts"], counts), "strict exact case counts")
    return {"specification": expected_spec,
            "pin": {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()},
            "answer_intervals": intervals, "counts": counts}


def expected_fd(summaries):
    point, segment = {}, {}
    for item in summaries:
        spec = item["specification"]
        if spec["kind"] == "point":
            point[(spec["theta_id"], spec["direction"])] = item["answer_intervals"]
        else:
            segment[(spec["direction"], rational(spec["epsilon"]).denominator)] = item["answer_intervals"]
    require(len(point) == 39 and len(segment) == 6, "exact point/segment coverage")
    for name in {x[0] for x in point}:
        require(all(exact(point[(name, d)][0], point[(name, 0)][0]) for d in range(3)),
                "primal consistency across direction seeds")
    records = []
    for d in range(3):
        derivative = iwread(point[("baseline", d)][1])
        for den in (64, 128):
            epsilon = Fraction(1, den)
            name = "theta" + str(d+1)
            plus_id, minus_id = name+"_plus_1_"+str(den), name+"_minus_1_"+str(den)
            plus = iwread(point[(plus_id, 0)][0])
            minus = iwread(point[(minus_id, 0)][0])
            quotient = ((plus[0]-minus[1])/(2*epsilon),
                        (plus[1]-minus[0])/(2*epsilon))
            third = iwread(segment[(d, den)][3])
            sup = max(abs(third[0]), abs(third[1]))
            error = epsilon**2 * sup
            fd_derivative = quotient[0]-error, quotient[1]+error
            meet = max(derivative[0], fd_derivative[0]), min(derivative[1], fd_derivative[1])
            require(meet[0] <= meet[1], "derivative enclosure intersection")
            records.append({"direction": d, "epsilon": qwire(epsilon),
                            "plus_theta_id": plus_id, "minus_theta_id": minus_id,
                            "central_difference": iwire(quotient), "segment_jet3": iwire(third),
                            "sup_abs_jet3": qwire(sup), "truncation_bound": qwire(error),
                            "direct_derivative": iwire(derivative),
                            "derivative_from_FD_and_bound": iwire(fd_derivative),
                            "intersection": iwire(meet),
                            "theorem": "jet3=f'''/6; central error <=epsilon^2 sup|jet3|"})
    return records


def verify_registered(input_bytes, read, file_names):
    """read(name)->full bytes. A separate owner enforces filesystem/lifecycle."""
    specs = registered_specs(input_bytes)
    names = ["INPUT.original.json"] + [x["path"] for x in specs] + ["RESULT.json"]
    require(type(file_names) is list and all(type(x) is str for x in file_names)
            and len(file_names) == len(set(file_names)) == 47
            and set(file_names) == set(names), "exact successful output namespace")
    original = read("INPUT.original.json")
    require(type(original) is bytes and original == input_bytes, "complete original input copy")
    total = len(original)
    summaries = []
    for spec in specs:
        raw = read(spec["path"])
        require(type(raw) is bytes and len(raw) <= MAX_FILE, "full case byte cap")
        total += len(raw)
        require(total <= MAX_TOTAL, "whole successful output read cap")
        summaries.append(verify_case(raw, spec))
    raw_result = read("RESULT.json")
    require(type(raw_result) is bytes and len(raw_result) <= MAX_FILE, "result byte cap")
    result = loads(raw_result)
    require(dumps(result) == raw_result, "canonical result")
    before_result = total
    total += len(raw_result)
    require(total <= MAX_TOTAL, "whole bytes including result")
    expected = {
        "schema": "ndu.Q4.interval-jet-oracle.result.v1", "input_sha256": INPUT_SHA256,
        "oracle_theory_git": THEORY, "contract_git": CONTRACT, "positivity_git": POSITIVITY,
        "status": "COMPLETE_INTERVAL_ENCLOSURES", "cases": summaries,
        "finite_difference_bounds": expected_fd(summaries),
        "counts": {"theta_points": 13, "point_direction_evaluations": 39,
                   "segment_jet_evaluations": 6, "total_evaluations": 45,
                   "risk_rows": 270, "integer_isqrt_calls": 540,
                   "operations": sum(x["counts"]["operations"] for x in summaries),
                   "operation_cap": 45 * MAX_OPERATIONS},
        "scope": {"own_Q4_only": True, "fixed_external_mu": True,
                  "physical_graph_reexecuted": False, "optimal_value_claimed": False,
                  "source_or_H_lifecycle_admission": False},
        "output_budget_before_result": {"charged_bytes": before_result,
                                       "attempted_files": 46, "reservation_refunds": 0},
        "actual_H_identity": None}
    require(exact(result, expected), "complete RESULT/source/spec/case/FD/budget join")
    return {"schema": "ndu.Q4.interval-jet-oracle.saved-verification.v1",
            "status": "VERIFIED_SAVED_ENCLOSURES", "counts": expected["counts"],
            "complete_output_files": 47, "complete_output_bytes": total,
            "fraction_arithmetic_and_square_witnesses_checked": True,
            "full_symbolic_d09_operation_graph_checked": True,
            "central_difference_error_bounds_checked": True,
            "new_root_solver_calls": 0, "producer_or_graph_imports": False,
            "source_and_H_lifecycle_admission": False,
            "finite_difference_bounds": expected["finite_difference_bounds"]}
