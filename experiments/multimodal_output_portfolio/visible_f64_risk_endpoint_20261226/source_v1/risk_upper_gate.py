"""Pure risk-envelope producer. No exp, sampling, C0, proof, load or native call."""
from fractions import Fraction as Q
from probability_words import (
    SQ, Q_MAX, GRID, ProbabilityInputError, checked, integer, rational,
    decode_probability_word, upper_endpoint)
from risk_exact_records import clone

EXP_SCALE = 1 << 128
FEE_DENOMINATOR = 1024
PROFILE = "risk.visible-f64-conservative-endpoint.v1"
SHA_CHARS = "0123456789abcdef"

def _sha(value, name):
    if (type(value) is not str or len(value) != 64
            or any(c not in SHA_CHARS for c in value)):
        raise ProbabilityInputError(name + ": exact SHA256 text required")

def _binding(binding, word):
    required = {"kind", "producer_source_sha256", "owner_sha256",
                "visible_history_sha256", "return_artifact_sha256",
                "field_path", "action_id", "event", "word_be_hex", "target_free"}
    if type(binding) is not dict or set(binding) != required:
        raise ProbabilityInputError("Complete probability source binding required")
    if binding["kind"] not in ("synthetic_fixture", "retained_actual_return"):
        raise ProbabilityInputError("Explicit probability evidence kind")
    for name in ("producer_source_sha256", "owner_sha256", "visible_history_sha256",
                 "return_artifact_sha256"):
        _sha(binding[name], name)
    path = binding["field_path"]
    if (type(path) is not tuple or not 1 <= len(path) <= 8
            or any(type(s) is not str or not 1 <= len(s) <= 64 for s in path)
            or type(binding["action_id"]) is not str
            or not 1 <= len(binding["action_id"]) <= 64
            or binding["event"] != "child1_visible_successor"
            or binding["word_be_hex"] != word or binding["target_free"] is not True):
        raise ProbabilityInputError("Probability field/event/source binding differs")
    # These fields bind a claim to an artifact; they do not authenticate its origin.
    return dict(binding)

def admit_request(request):
    expected = {"p_word", "probability_binding", "cost", "child0", "child1",
                "parent", "exp_evidence"}
    if type(request) is not dict or set(request) != expected:
        raise ProbabilityInputError("Exact bounded request dictionary required")
    word = request["p_word"]
    if (type(word) is not str or len(word) != 16
            or any(c not in SHA_CHARS for c in word)):
        raise ProbabilityInputError("Canonical probability word required")
    cost = rational(request["cost"], "cost", Q(), Q(1), 128)
    m0 = rational(request["child0"], "child0", Q(), Q(256), 128)
    m1 = rational(request["child1"], "child1", Q(), Q(256), 128)
    parent = rational(request["parent"], "parent", Q(), Q(256), 128)
    binding = _binding(request["probability_binding"], word)
    bound = request["exp_evidence"]
    keys = {"kind", "producer_source_sha256", "return_artifact_sha256",
            "x", "denominator", "lower_numerator", "upper_numerator"}
    if type(bound) is not dict or set(bound) != keys:
        raise ProbabilityInputError("Complete fee-enclosure evidence required")
    if bound["kind"] not in ("synthetic_fixture", "retained_actual_return"):
        raise ProbabilityInputError("Explicit fee evidence kind")
    for name in ("producer_source_sha256", "return_artifact_sha256"):
        _sha(bound[name], "fee " + name)
    rational(bound["x"], "fee x", Q(), Q(4), 130)
    if bound["x"] != 4 * cost:
        raise ProbabilityInputError("Fee enclosure x differs from eta4 cost")
    if type(bound["denominator"]) is not int or bound["denominator"] != EXP_SCALE:
        raise ProbabilityInputError("Exact fee dyadic denominator required")
    lo = integer(bound["lower_numerator"], "fee lower", EXP_SCALE, 55*EXP_SCALE-1)
    hi = integer(bound["upper_numerator"], "fee upper", lo, 55*EXP_SCALE-1)
    return {"p_word": word, "probability_binding": binding, "cost": cost,
            "child0": m0, "child1": m1, "parent": parent, "exp_evidence": dict(bound)}

def _quantize(value, scale, upward, label):
    numerator = checked(value.numerator * scale)
    denominator = value.denominator
    q = ((numerator + denominator - 1) // denominator
         if upward else numerator // denominator)
    return {"label": label, "value": value, "scale": scale,
            "numerator": numerator, "denominator": denominator,
            "direction": "ceil" if upward else "floor", "integer": q}

def prepare_upper_gate(request, *, check, retain):
    """Explicit compute admission and returned-prefix preservation.

    Caller first retains the original request, including rejected requests.
    retain receives detached exact data. No deadline check precedes preserving
    a value that has just been computed. A callback failure fails this call.
    Supplied evidence is format/consistency checked, not independently authenticated.
    """
    if not callable(check) or not callable(retain):
        raise ProbabilityInputError("Explicit check and retainer required")
    counts = {"word_decodes_returned": 0, "quantizations_returned": 0,
              "endpoint_returned": 0, "gate_computations_returned": 0,
              "retention_errors": 0}
    answer = None
    primary = None
    def emit(stage, **fields):
        try:
            retain(clone({"stage": stage, **fields}))
        except BaseException:
            counts["retention_errors"] += 1
            raise
    try:
        check()
        r = admit_request(request)
        emit("upper_gate_intent", request=r)
        decoded = decode_probability_word(r["p_word"])
        counts["word_decodes_returned"] += 1
        emit("probability_word_returned", result=decoded)
        p = decoded["exact_value"]
        quants = []
        for label, value, scale, upward in (
                ("child0", r["child0"], SQ, True),
                ("child1", r["child1"], SQ, True),
                ("parent", r["parent"], SQ, False),
                ("fee", Q(r["exp_evidence"]["upper_numerator"], EXP_SCALE),
                 FEE_DENOMINATOR, True)):
            check()
            row = _quantize(value, scale, upward, label)
            counts["quantizations_returned"] += 1
            quants.append(row)
            emit("quantization_returned", result=row)
        q0, q1, qp, fn = (row["integer"] for row in quants)
        for label, q in (("q0", q0), ("q1", q1), ("qP", qp)):
            integer(q, label, 0, Q_MAX)
        integer(fn, "fee numerator", FEE_DENOMINATOR, 56320)
        check()
        endpoint = upper_endpoint(p, q0, q1)
        counts["endpoint_returned"] += 1
        emit("risk_endpoint_returned", result=endpoint)
        check()
        n = endpoint["risk_numerator"]
        fd = FEE_DENOMINATOR
        fee_upper = Q(fn, fd)
        e0 = checked(Q(q0, SQ) - r["child0"])
        e1 = checked(Q(q1, SQ) - r["child1"])
        ep = checked(r["parent"] - Q(qp, SQ))
        a = checked((1-p)*r["child0"] + p*r["child1"])
        child_slack = checked((1-p)*e0 + p*e1)
        probability_slack = endpoint["probability_slack"]
        safe_a = endpoint["risk_endpoint_child_mixture"]
        el = Q(r["exp_evidence"]["lower_numerator"], EXP_SCALE)
        eu = Q(r["exp_evidence"]["upper_numerator"], EXP_SCALE)
        loss_min = checked(fee_upper*(child_slack+probability_slack)
                           + (fee_upper-eu)*a + ep)
        loss_max = checked(fee_upper*(child_slack+probability_slack)
                           + (fee_upper-el)*a + ep)
        coarse = checked(
            fee_upper*(Q(1,SQ)+endpoint["probability_slack_upper"])
            + (eu-el+Q(1,fd))*a + Q(1,SQ))
        weighted_integer = n*q1 + (GRID-n)*q0
        left, right = fn*weighted_integer, fd*GRID*qp
        host_word = int(left <= right)
        counts["gate_computations_returned"] += 1
        arguments = (n+512*GRID, fn+65536*fd, q0, q1, qp)
        answer = {
            "schema": "risk.visible-f64-upper-request.v1", "profile": PROFILE,
            "request": r, "decoded_probability": decoded,
            "endpoint": endpoint, "quantization": tuple(quants),
            "arguments": arguments, "budget_scale": SQ,
            "fee_upper": fee_upper, "fee_lower_evidence": el, "fee_upper_evidence": eu,
            "original_child_upper_mixture": a, "safe_child_upper_mixture": safe_a,
            "child_slacks": (e0,e1), "child_mixture_slack": child_slack,
            "parent_floor_slack": ep,
            "original_gate_margin_interval": (checked(r["parent"]-eu*a),
                                              checked(r["parent"]-el*a)),
            "integer_gate_margin": checked(Q(qp,SQ)-fee_upper*safe_a),
            "rounding_rejection_loss_interval": (loss_min, loss_max),
            "coarse_rounding_loss_upper": coarse,
            "weighted_integer": weighted_integer, "left_integer": left,
            "right_integer": right, "host_upper_gate_word": host_word,
            "probability_role": "risk_upper_parameter_only",
            "law_probability_word_unchanged": r["p_word"],
            "source_authentication_performed_here": False,
            "backend_execution_performed_here": False,
            "real_risk_implication_requires_authenticated_sources": True,
            "reject_means_original_infeasible": False,
        }
        emit("upper_gate_returned", result=answer)
        return answer
    except BaseException as error:
        primary = {"type": type(error).__name__, "message": str(error)}
        raise
    finally:
        try:
            emit("upper_gate_final", counts=dict(counts), answer=answer, error=primary)
        except BaseException:
            if primary is None:
                raise

def interpret_abi_return(arguments, returned):
    """Pure passive comparison, not evidence of an actual HIA invocation.

    The caller must pair these exact words with the retained preparation and
    authenticate any actual native return separately.
    """
    if type(arguments) is not tuple or len(arguments) != 5:
        raise ProbabilityInputError("Five exact ABI words required")
    words = tuple(integer(v, "u32 argument", 0, (1<<32)-1) for v in arguments)
    packed_p, packed_f, q0, q1, qp = words
    n, d = packed_p % 512, packed_p // 512
    fn, fd = packed_f % 65536, packed_f // 65536
    if d != GRID or not 0 <= n <= d or fd != FEE_DENOMINATOR:
        raise ProbabilityInputError("New endpoint profile ABI differs")
    integer(fn, "fn", fd, 56320)
    for q in (q0,q1,qp):
        integer(q, "quantized budget", 0, Q_MAX)
    integer(returned, "return word", 0, 2)
    if returned == 2:
        raise ProbabilityInputError("ABI returned invalid-domain, not a risk verdict")
    left = fn*(n*q1+(d-n)*q0)
    right = fd*d*qp
    expected = int(left <= right)
    if returned != expected:
        raise ArithmeticError("Retained return differs from exact upper-gate arithmetic")
    return {"arguments": words, "supplied_return": returned, "expected": expected,
            "left": left, "right": right,
            "meaning": "conditional_upper_gate_proved" if returned else "upper_gate_unproved",
            "original_infeasible_claimed": False,
            "source_and_backend_authentication_performed_here": False}
