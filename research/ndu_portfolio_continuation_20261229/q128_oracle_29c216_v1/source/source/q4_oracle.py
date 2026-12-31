"""Independent d09 closed-form Q4 oracle; no physical/control/direction imports."""
from fractions import Fraction
import hashlib
import json
import re

from interval_core import Ledger, Jets, SCALE, MAX_OPERATIONS, fraction_pair

INPUT_SHA256 = "5c141e42e468e8ddc73dde52c5b51bdeb3cdd79db1d8edcf52cfb3ad09df0901"
ORACLE_THEORY_GIT = "d09c90fadf878ebe46fe1bc393bd2fce89837bb1"
CONTRACT_GIT = "c76f2cf94c78097c98bd444b81e77aac9eee6761"
POSITIVITY_GIT = "115b006ff244a1fc960443049a5fc3444a7d87e8"
CASE_SCHEMA = "ndu.Q4.interval-jet-oracle.case.v1"
RESULT_SCHEMA = "ndu.Q4.interval-jet-oracle.result.v1"
MAX_FILE = 3 * 1024 * 1024
MAX_TOTAL = 144 * 1024 * 1024
MAX_CASES = 45
INTEGER = re.compile(r"0|-?[1-9][0-9]*\Z")


class OracleEvaluationError(RuntimeError):
    def __init__(self, message, prefix, pending_name=None, pending_bytes=None):
        super().__init__(message)
        self.prefix = prefix
        self.pending_name = pending_name
        self.pending_bytes = pending_bytes


def canonical(value):
    return json.dumps(value, ensure_ascii=True, allow_nan=False,
                      sort_keys=True, separators=(",", ":")).encode("ascii") + b"\n"


def _q(tag):
    if (type(tag) is not list or len(tag) != 2
            or any(type(x) is not str or len(x) > 12 or not INTEGER.fullmatch(x)
                   for x in tag)):
        raise ValueError("canonical rational pair")
    n, d = int(tag[0]), int(tag[1])
    if d <= 0:
        raise ValueError("rational denominator")
    f = Fraction(n, d)
    if fraction_pair(f) != tag or max(abs(n).bit_length(), d.bit_length()) > 32:
        raise ValueError("canonical 32-bit input rational")
    return f


def _no_duplicates(items):
    result = {}
    for k, v in items:
        if k in result:
            raise ValueError("duplicate JSON key")
        result[k] = v
    return result


def specifications(input_bytes):
    if type(input_bytes) is not bytes or hashlib.sha256(input_bytes).hexdigest() != INPUT_SHA256:
        raise ValueError("complete original fixed input SHA")
    data = json.loads(input_bytes, object_pairs_hook=_no_duplicates,
                      parse_float=lambda _: (_ for _ in ()).throw(ValueError("float")),
                      parse_constant=lambda _: (_ for _ in ()).throw(ValueError("constant")))
    registry = data["theta_registry"]
    if type(registry) is not list or len(registry) != 13:
        raise ValueError("13 registered points")
    specs = []
    for index, point in enumerate(registry):
        theta = [_q(x["q"]) for x in point["theta"]]
        for direction in range(3):
            bounds = [[fraction_pair(x), fraction_pair(x)] for x in theta]
            specs.append({"id": "point/" + point["id"] + "/theta" + str(direction + 1),
                          "path": "cases/p%02d_d%d.json" % (index, direction),
                          "kind": "point", "theta_id": point["id"],
                          "direction": direction, "bounds": bounds, "epsilon": None})
    for direction in range(3):
        for denominator in (64, 128):
            epsilon = Fraction(1, denominator)
            bounds = [[["0", "1"], ["0", "1"]] for _ in range(3)]
            bounds[direction] = [fraction_pair(-epsilon), fraction_pair(epsilon)]
            specs.append({"id": "segment/theta%d/e%d" % (direction + 1, denominator),
                          "path": "cases/s_d%d_e%d.json" % (direction, denominator),
                          "kind": "segment", "theta_id": None,
                          "direction": direction, "bounds": bounds,
                          "epsilon": fraction_pair(epsilon)})
    if len(specs) != MAX_CASES:
        raise ValueError("fixed case count")
    return specs


def evaluate_spec(spec):
    ledger = Ledger()
    j = Jets(ledger)
    rows = []
    origins = []
    try:
        theta = tuple(j.parameter("theta" + str(i + 1),
                                  tuple(_q(q) for q in spec["bounds"][i]),
                                  spec["direction"] == i) for i in range(3))
        one, half, p = j.c(1), j.c(1, 2), j.c(1, 2000)
        k = j.add(j.c(3, 8), j.scale(theta[2], 1, 32))
        ell = j.sub(j.c(1, 8), j.scale(theta[2], 1, 32))

        def risk(label, probability, net, closed_mean=None, closed_variance=None):
            mean_moment = j.total([j.mul(probability[i], net[i]) for i in range(4)])
            second = j.total([j.mul(probability[i], j.square(net[i])) for i in range(4)])
            variance_moment = j.sub(second, j.square(mean_moment))
            pair_terms = []
            for left in range(4):
                for right in range(left + 1, 4):
                    delta = j.sub(net[left], net[right])
                    pair_terms.append(j.mul(j.mul(probability[left], probability[right]),
                                            j.square(delta)))
            variance_pairwise = j.total(pair_terms)
            variance = j.meet(variance_moment, variance_pairwise)
            mean = mean_moment
            if closed_mean is not None:
                mean = j.meet(mean, closed_mean)
            if closed_variance is not None:
                variance = j.meet(variance, closed_variance)
            radicand = j.add(one, j.scale(variance, 4))
            root = j.sqrt(radicand)
            g = j.sub(mean, j.scale(j.sub(root, one), 1, 8))
            record = {"label": label, "p": probability, "net": net,
                      "mean_moment": mean_moment, "second_moment": second,
                      "variance_moment": variance_moment,
                      "variance_pairwise": variance_pairwise,
                      "closed_mean": closed_mean, "closed_variance": closed_variance,
                      "mean": mean, "variance": variance,
                      "radicand": radicand, "sqrt_jet": root, "Gplus_jet": g}
            rows.append(record)
            return g

        def last_B(label, a, b):
            u, v = j.scale(ell, 1, 2), j.scale(k, 1, 2)
            r = j.add(j.add(j.c(3, 16), j.scale(b, 1, 8)),
                      j.scale(theta[1], 1, 128))
            s = j.sub(half, r)
            cb = j.sub(j.sub(j.scale(j.add(j.mul(j.sub(one, ell), a),
                                                j.mul(j.sub(one, k), b)), 1, 2),
                            one), j.c(1, 1000))
            net = (cb, j.add(cb, u), j.add(cb, v),
                   j.sub(j.add(j.add(cb, u), v), p))
            mean_closed = j.sub(j.add(cb, j.c(1, 8)), j.scale(r, 1, 2000))
            constant = j.add(j.sub(j.scale(j.mul(u, v), 2), j.c(1, 8000)),
                             j.c(1, 4000000))
            variance_closed = j.sub(
                j.add(j.scale(j.square(j.sub(u, v)), 1, 4), j.mul(r, constant)),
                j.scale(j.square(r), 1, 4000000))
            g = risk(label, (r, s, s, r), net, mean_closed, variance_closed)
            value = j.sub(j.scale(g, 4, 5), p)
            rows[-1]["state"] = {"a": a, "b": b, "k": k, "ell": ell,
                                 "u": u, "v": v, "C_B": cb, "r": r}
            rows[-1]["action_value"] = value
            return value

        request_values = []
        for request in range(2):
            a = j.add(j.c(1, 4) if request == 0 else j.c(1, 2),
                      j.scale(theta[0], 1, 32))
            b = j.sub(j.c(1, 4), j.scale(theta[0], 1, 32))
            a0, b0 = j.mul(j.sub(one, k), a), j.mul(j.sub(one, ell), b)
            value00 = last_B("x%d/B_after_00" % request, a0, b0)
            value_reset = last_B("x%d/B_after_reset" % request, a, b)
            ca = j.sub(j.sub(j.scale(j.add(a0, b0), 1, 2), one), j.c(1, 1000))
            net = (j.sub(value00, p), j.add(ca, j.scale(k, 1, 2)),
                   j.add(ca, j.scale(ell, 1, 2)), j.sub(value_reset, j.c(3, 2000)))
            r = j.add(j.add(j.c(3, 16), j.scale(a, 1, 8)),
                      j.scale(theta[1], 1, 128))
            s = j.sub(half, r)
            g = risk("x%d/A_root" % request, (r, s, s, r), net)
            value = j.sub(j.scale(g, 4, 5), p)
            rows[-1]["state"] = {"a": a, "b": b, "a0": a0, "b0": b0,
                                 "k": k, "ell": ell, "C_A": ca, "r": r,
                                 "B00": value00, "Breset": value_reset}
            rows[-1]["action_value"] = value
            origins.append({"request": request, "a": a, "b": b, "a0": a0, "b0": b0})
            request_values.append(value)
        answer = j.scale(j.add(request_values[0], request_values[1]), 1, 2)
        if ledger.sqrt_rows != 6 or ledger.isqrt_calls != 12:
            raise ValueError("six risk rows and twelve endpoint isqrt calls")
        for r in ledger.records:
            if len(canonical(r)) > (2048 if r["op"] == "sqrt" else 320):
                raise ValueError("per-operation complete record byte cap")
        result = {"schema": CASE_SCHEMA, "input_sha256": INPUT_SHA256,
                  "oracle_theory_git": ORACLE_THEORY_GIT,
                  "positivity_git": POSITIVITY_GIT, "specification": spec,
                  "scale_bits": 128, "coefficient_convention": "derivative/factorial",
                  "theta_jets": theta, "origins": origins, "risk_rows": rows,
                  "request_value_jets": request_values, "answer_jet": answer,
                  "answer_intervals": [ledger.interval(x) for x in answer],
                  "counts": {"operations": len(ledger.records), "risk_rows": 6,
                             "sqrt_interval_calls": 6, "integer_isqrt_calls": 12},
                  "ledger": ledger.records}
        if len(canonical(result)) > MAX_FILE:
            raise ValueError("complete case file cap")
        return result
    except Exception as exc:
        prefix = {"schema": "ndu.Q4.interval-jet-oracle.failure-prefix.v1",
                  "specification": spec, "ledger": ledger.records,
                  "completed_risk_rows": rows, "origins": origins,
                  "counts": {"operations": len(ledger.records),
                             "risk_rows": ledger.sqrt_rows,
                             "integer_isqrt_calls": ledger.isqrt_calls}}
        raise OracleEvaluationError(type(exc).__name__ + ": " + str(exc)[:512], prefix) from exc


def _interval_from_wire(value):
    return tuple(Fraction(int(value[k][0]), int(value[k][1])) for k in ("lo", "hi"))


def _interval_wire(value):
    return {"lo": fraction_pair(value[0]), "hi": fraction_pair(value[1])}


def finish_summary(case_summaries):
    if len(case_summaries) != 45:
        raise ValueError("complete fixed summary")
    points = {}
    segments = {}
    for item in case_summaries:
        spec, jets = item["specification"], item["answer_intervals"]
        if spec["kind"] == "point":
            points[(spec["theta_id"], spec["direction"])] = jets
        else:
            segments[(spec["direction"], int(spec["epsilon"][1]))] = jets
    for theta_id in {key[0] for key in points}:
        if any(points[(theta_id, direction)][0] != points[(theta_id, 0)][0]
               for direction in range(3)):
            raise ValueError("same-point primal interval differs across directions")
    fd_rows = []
    for direction in range(3):
        direct = _interval_from_wire(points[("baseline", direction)][1])
        for denominator in (64, 128):
            epsilon = Fraction(1, denominator)
            stem = "theta" + str(direction + 1)
            plus_id = stem + "_plus_1_" + str(denominator)
            minus_id = stem + "_minus_1_" + str(denominator)
            plus = _interval_from_wire(points[(plus_id, 0)][0])
            minus = _interval_from_wire(points[(minus_id, 0)][0])
            central = ((plus[0] - minus[1]) / (2 * epsilon),
                       (plus[1] - minus[0]) / (2 * epsilon))
            third = _interval_from_wire(segments[(direction, denominator)][3])
            sup_jet3 = max(abs(third[0]), abs(third[1]))
            remainder = epsilon * epsilon * sup_jet3
            from_fd = (central[0] - remainder, central[1] + remainder)
            intersection = (max(direct[0], from_fd[0]), min(direct[1], from_fd[1]))
            if intersection[0] > intersection[1]:
                raise ValueError("proved derivative enclosures do not intersect")
            fd_rows.append({"direction": direction, "epsilon": fraction_pair(epsilon),
                            "plus_theta_id": plus_id, "minus_theta_id": minus_id,
                            "central_difference": _interval_wire(central),
                            "segment_jet3": _interval_wire(third),
                            "sup_abs_jet3": fraction_pair(sup_jet3),
                            "truncation_bound": fraction_pair(remainder),
                            "direct_derivative": _interval_wire(direct),
                            "derivative_from_FD_and_bound": _interval_wire(from_fd),
                            "intersection": _interval_wire(intersection),
                            "theorem": "jet3=f'''/6; central error <=epsilon^2 sup|jet3|"})
    return fd_rows


def produce_registered(input_bytes, put):
    """A caller-owned bounded put(name, complete_bytes), no filesystem/runtime here.

    Charge is not refunded if put fails. On error, pending complete bytes and
    bounded arithmetic prefix remain on OracleEvaluationError for the caller.
    """
    specs = specifications(input_bytes)
    charged, attempted_files, summaries = 0, 0, []
    pending_name = None
    pending_bytes = None

    def emit(name, raw):
        nonlocal charged, attempted_files, pending_name, pending_bytes
        if type(raw) is not bytes or len(raw) > MAX_FILE:
            raise ValueError("output single-file cap")
        charged += len(raw)
        attempted_files += 1
        pending_name, pending_bytes = name, raw
        if charged > MAX_TOTAL or attempted_files > 47:
            raise ValueError("nonrefundable output budget")
        put(name, raw)
        pending_name, pending_bytes = None, None

    try:
        emit("INPUT.original.json", input_bytes)
        for spec in specs:
            record = evaluate_spec(spec)
            raw = canonical(record)
            emit(spec["path"], raw)
            summaries.append({"specification": spec,
                              "pin": {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()},
                              "answer_intervals": record["answer_intervals"],
                              "counts": record["counts"]})
        fd = finish_summary(summaries)
        operations = sum(x["counts"]["operations"] for x in summaries)
        result = {"schema": RESULT_SCHEMA, "input_sha256": INPUT_SHA256,
                  "oracle_theory_git": ORACLE_THEORY_GIT,
                  "contract_git": CONTRACT_GIT, "positivity_git": POSITIVITY_GIT,
                  "status": "COMPLETE_INTERVAL_ENCLOSURES", "cases": summaries,
                  "finite_difference_bounds": fd,
                  "counts": {"theta_points": 13, "point_direction_evaluations": 39,
                             "segment_jet_evaluations": 6, "total_evaluations": 45,
                             "risk_rows": 270, "integer_isqrt_calls": 540,
                             "operations": operations, "operation_cap": 45 * MAX_OPERATIONS},
                  "scope": {"own_Q4_only": True, "fixed_external_mu": True,
                            "physical_graph_reexecuted": False, "optimal_value_claimed": False,
                            "source_or_H_lifecycle_admission": False},
                  "output_budget_before_result": {"charged_bytes": charged,
                                                  "attempted_files": attempted_files,
                                                  "reservation_refunds": 0},
                  "actual_H_identity": None}
        emit("RESULT.json", canonical(result))
        return {"result": result, "output_budget_after_result":
                {"charged_bytes": charged, "attempted_files": attempted_files,
                 "reservation_refunds": 0}}
    except Exception as exc:
        extra = exc.prefix if isinstance(exc, OracleEvaluationError) else None
        prefix = {"completed_cases": summaries, "current_arithmetic_prefix": extra,
                  "charged_bytes": charged, "attempted_files": attempted_files,
                  "reservation_refunds": 0}
        raise OracleEvaluationError(type(exc).__name__ + ": " + str(exc)[:512],
                                    prefix, pending_name, pending_bytes) from exc
