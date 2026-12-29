"""Twenty-four admission refusals and four exact-resource refusals, fixed in source."""
from copy import deepcopy
from fractions import Fraction as F
from lp_arithmetic import AdmissionError, Arithmetic, Limits, ResourceFailure
from lp_fixtures import problem, row
from lp_solver import solve


def invalid_cases():
    base = problem([row(0, F(1, 2), (2, 1, 20), (1, 2, 37)),
                    row(1, F(1, 2), (2, 1, 20), (1, 2, 37))], F(3, 2))
    cases = []

    def changed(name, code, edit):
        current = deepcopy(base); edit(current); cases.append((name, code, current))

    changed("schema", "schema", lambda x: x.update(schema="unknown"))
    changed("unknown_top_key", "keys", lambda x: x.update(extra=0))
    changed("missing_identity", "keys", lambda x: x["identities"].pop("law"))
    changed("empty_identity", "text", lambda x: x["identities"].update(law=""))
    changed("empty_contexts", "context_count", lambda x: x.update(contexts=[]))
    changed("context_count_limit", "context_count", lambda x: x.update(contexts=[deepcopy(x["contexts"][0]) for _ in range(129)]))
    changed("duplicate_id", "duplicate_id", lambda x: x["contexts"][1].update(id="row0"))
    changed("invalid_id", "identifier", lambda x: x["contexts"][0].update(id="not an id"))
    changed("feature_width_limit", "feature_width", lambda x: x["contexts"][0].update(visible=[[0, 1]]*16))
    changed("feature_width_mismatch", "feature_width", lambda x: x["contexts"][1].update(visible=[]))
    changed("float_rational", "rational_pair", lambda x: x.update(budget=[1.5, 1]))
    changed("bool_rational", "rational_pair", lambda x: x.update(budget=[True, 1]))
    changed("zero_denominator", "denominator", lambda x: x.update(budget=[1, 0]))
    changed("negative_denominator", "denominator", lambda x: x.update(budget=[-1, -1]))
    changed("input_bits", "input_bits", lambda x: x.update(budget=[1 << 256, 1]))
    changed("zero_weight", "weight", lambda x: x["contexts"][0].update(weight=[0, 1]))
    changed("weight_sum", "weight_sum", lambda x: x["contexts"][0].update(weight=[1, 3]))
    changed("zero_ndu", "moment", lambda x: x["contexts"][0]["actions"]["stop"].update(ndu=[0, 1]))
    changed("negative_external", "moment", lambda x: x["contexts"][0]["actions"]["stop"].update(external=[-1, 1]))
    changed("unknown_action", "actions", lambda x: x["contexts"][0]["actions"].update(hidden=deepcopy(x["contexts"][0]["actions"]["stop"])))
    changed("empty_actions", "actions", lambda x: x["contexts"][0].update(actions={}))
    changed("negative_work", "work", lambda x: x["contexts"][0]["actions"]["stop"].update(max_work=-1))
    changed("nonpositive_budget", "budget", lambda x: x.update(budget=[0, 1]))
    changed("cap_limit", "cap", lambda x: x.update(cap=41))
    return cases


def caught_row(name, expected_type, expected_code, function, arithmetic):
    result, error = None, None
    try:
        result = function()
    except Exception as caught:
        error = caught
    return {"case": name, "expected_type": expected_type.__name__, "expected_code": expected_code,
            "actual_type": None if error is None else type(error).__name__,
            "actual_code": None if error is None else getattr(error, "code", None),
            "actual_message": None if error is None else str(error),
            "unexpected_return": result, "arithmetic": arithmetic.snapshot(),
            "matches": isinstance(error, expected_type) and getattr(error, "code", None) == expected_code}


def run(store, deadline, ledgers):
    refusals = []
    for name, code, raw in invalid_cases():
        store.raw("invalid_"+name+".input.json", raw)
        arithmetic = Arithmetic(deadline=deadline, emit=lambda event, n=name: store.event({"case": n, **event}))
        ledgers.append(arithmetic)
        result = caught_row(name, AdmissionError, code, lambda: solve(raw, arithmetic), arithmetic)
        store.save("invalid_"+name+".returned.json", result)
        if not result["matches"]:
            raise AssertionError("A fixed admission refusal did not match its declared outcome")
        refusals.append(result)
    raw = problem([row(0, 1, (2, 1, 20), (1, 2, 37))], F(3, 2))
    resources = []

    def check(name, arithmetic, expected_type, code, function, expected_counts=None):
        ledgers.append(arithmetic)
        store.event({"stage": "before_resource_fixture", "case": name})
        result = caught_row(name, expected_type, code, function, arithmetic)
        if expected_counts is not None:
            result["expected_counts"] = expected_counts
            result["counts_match"] = all(result["arithmetic"][k] == v for k, v in expected_counts.items())
        store.save("resource_"+name+".returned.json", result)
        if not result["matches"] or not result.get("counts_match", True):
            raise AssertionError("A fixed resource refusal did not match its declared outcome")
        resources.append(result)

    limited = Arithmetic(Limits(operations=1), deadline=deadline, emit=store.event)
    check("operation_cap", limited, ResourceFailure, "operation_cap", lambda: solve(raw, limited),
          {"entered": 1, "returned": 1, "validated": 1, "refused": 1})
    bits = Arithmetic(deadline=deadline, emit=store.event)

    def overflow_bits():
        factor = bits.input([1, 1 << 255], "fixed bit-limit factor")
        answer = F(1)
        for _ in range(17):
            answer = bits.mul(answer, factor)
        return answer

    check("intermediate_bits", bits, ResourceFailure, "intermediate_bits", overflow_bits,
          {"entered": 18, "returned": 18, "validated": 17, "maximum_bits": 4336})
    expired = Arithmetic(deadline=1, clock=lambda: 2, emit=store.event)
    check("expired_deadline", expired, ResourceFailure, "deadline", lambda: solve(raw, expired),
          {"entered": 0, "returned": 0, "validated": 0, "refused": 1})
    oversized = deepcopy(raw); oversized["identities"]["law"] = "x"*262144
    store.raw("resource_input_bytes.input.json", oversized)
    size = Arithmetic(deadline=deadline, emit=store.event)
    check("input_bytes", size, AdmissionError, "input_bytes", lambda: solve(oversized, size),
          {"entered": 0, "returned": 0, "validated": 0})
    store.event({"stage": "refusal_totals_before_assert", "admission_refusals": len(refusals),
                 "resource_refusals": len(resources)})
    if len(refusals) != 24 or len(resources) != 4:
        raise AssertionError("The frozen refusal matrix changed")
    return {"admission_refusals": refusals, "resource_refusals": resources}
