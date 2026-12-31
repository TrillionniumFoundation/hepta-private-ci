"""Independent work receipt relations, not equality to reference work."""
from .q_contract import (ADAPTER_ERRORS, ADAPTER_POSITIVE, ADAPTER_REJECT,
                         DIRECT_ERRORS, DIRECT_POSITIVE, DIRECT_REJECT, POSITIVE_WORK)
from .q_decode import record

KINDS = frozenset(("require", "integer_shift", "integer_sub", "integer_add",
                   "integer_mul", "integer_divmod", "wire_encode", "wire_hash",
                   "minimum", "maximum", "finish"))

def expectation(case_id):
    positives = DIRECT_POSITIVE + ADAPTER_POSITIVE
    if case_id in positives:
        count = POSITIVE_WORK[positives.index(case_id)]
        return None, None, count, count
    if case_id in ADAPTER_REJECT:
        code, attempts, completed = ADAPTER_ERRORS[ADAPTER_REJECT.index(case_id)]
        return "dyadic_endpoint_v1.bounded.BridgeError", code, attempts, completed
    index = DIRECT_REJECT.index(case_id)
    code, attempts, completed = DIRECT_ERRORS[index]
    name = ("builtins.ValueError" if index == 16 else "builtins.TypeError" if index == 17
            else "dyadic_endpoint_v1.bounded.BridgeDeadline" if index == 15
            else "dyadic_endpoint_v1.bounded.BridgeError")
    return name, code, attempts, completed

def check_work(case_id, value, kwargs, done, budget):
    _, _, attempts, completed = expectation(case_id)
    if attempts is None:
        budget.require(value is None and done["work_attempts"] is None
                       and done["work_completed"] is None, "pre-Work refusal")
        return None
    w = record(value, "dyadic_endpoint_v1.contract.WorkSnapshot", budget)
    for key in ("attempts", "completed", "operation_limit", "elapsed_ns", "deadline_ns",
                "maximum_integer_bits_observed"):
        budget.require(type(w[key]) is int and w[key] >= 0, "work integer: " + key)
    budget.require(type(w["expired"]) is bool, "work expiry boolean")
    budget.require((w["attempts"], w["completed"]) == (attempts, completed),
                   "fixed observed primitive count")
    budget.require((done["work_attempts"], done["work_completed"]) == (attempts, completed),
                   "work and done crosslink")
    budget.require(w["operation_limit"] == kwargs["operation_limit"], "actual operation limit")
    budget.require(0 <= w["deadline_ns"] <= kwargs["deadline_ns"], "actual deadline bound")
    budget.require(0 <= w["elapsed_ns"] <= done["call_wall_ns"], "work inside measured call")
    budget.require(w["expired"] is (case_id == "F_R16"), "fixed expiry case")
    budget.require(w["maximum_integer_bits_observed"] <= 128, "core integer scope")
    if case_id == "F_P07":
        budget.require(w["maximum_integer_bits_observed"] == 124, "wide coefficient anchor")
    rows = w["by_kind"]
    budget.require(type(rows) is tuple and 1 <= len(rows) <= len(KINDS), "work kind rows")
    names, summed_a, summed_c = [], 0, 0
    for row in rows:
        budget.require(type(row) is tuple and len(row) == 3 and row[0] in KINDS,
                       "work kind tuple")
        name, a, c = row
        budget.require(type(a) is int and type(c) is int and 0 <= c <= a and a > 0,
                       "work kind counts")
        names.append(name)
        summed_a += a
        summed_c += c
    budget.require(names == sorted(set(names)), "unique ordered work kinds")
    budget.require((summed_a, summed_c) == (attempts, completed), "work totals by kind")
    return {"attempts": attempts, "completed": completed,
            "maximum_integer_bits": w["maximum_integer_bits_observed"],
            "expired": w["expired"]}
