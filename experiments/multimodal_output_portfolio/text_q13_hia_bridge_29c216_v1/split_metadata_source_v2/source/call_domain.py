"""Closed-call admission only; this module does not evaluate either Core.

U64 arguments are Python integers in the original workload JSON bytes and
canonical decimal strings in MAP/receipts. Never round-trip them through JS
Number. The caller must bind this source and both Core SHA values before submit.
Unsupported modes/alpha values raise before any workload is returned.
"""

U64_LIMIT = 1 << 64
CLASSES = 752
CASES = 4512
CASES_PER_BATCH = 188
ENTRIES = {"sum": "q13_sum", "affine": "q13_affine"}
ALLOWED_ALPHA = frozenset((21203, 32768))


class DomainError(ValueError):
    pass


def require(condition, message):
    if not condition:
        raise DomainError(message)


def uint64(value):
    require(type(value) is int and 0 <= value < U64_LIMIT,
            "Expected an exact uint64 integer, excluding bool")
    return value


def decimal_uint64(value):
    require(type(value) is str and 1 <= len(value) <= 20,
            "Expected a bounded uint64 decimal string")
    require(value == "0" or ("1" <= value[0] <= "9" and
                            all("0" <= c <= "9" for c in value)),
            "Expected canonical ASCII uint64 decimal spelling")
    result = int(value, 10)
    uint64(result)
    return result


def route(global_case):
    """Metadata permutation; global_case is retained, never renumbered."""
    require(type(global_case) is int and 0 <= global_case < CASES,
            "global_case must be an exact integer in [0,4512)")
    class_index, step = divmod(global_case, 6)
    if step < 5:
        role, role_ordinal = "sum", class_index * 5 + step
        batch, case_in_batch = divmod(role_ordinal, CASES_PER_BATCH)
    else:
        role, role_ordinal = "affine", class_index
        batch, case_in_batch = divmod(role_ordinal, CASES_PER_BATCH)
        batch += 20
    return {"global_case": global_case, "class_index": class_index,
            "step": step, "role": role, "role_ordinal": role_ordinal,
            "batch": batch, "case_in_batch": case_in_batch,
            "function": ENTRIES[role]}


def admit_case(role, case):
    """Reject outside the closed domain; never rewrite an argument/expected."""
    require(type(role) is str and role in ENTRIES, "Unknown role")
    require(type(case) is dict and set(case) == {"function", "arguments", "expected"},
            "Exact original workload case fields required")
    require(case["function"] == ENTRIES[role], "Wrong role entry")
    args = case["arguments"]
    require(type(args) is list and len(args) == 6, "Six arguments required")
    for value in args[:5]:
        uint64(value)
    require(type(args[5]) is bool, "Sixth argument must be bool")
    if role == "sum":
        require(args[5] is False, "sum only admits affine=False")
        # f1 is a feature/intermediate word here: no alpha restriction.
    else:
        require(args[5] is True, "affine only admits affine=True")
        require(args[1] in ALLOWED_ALPHA,
                "Unsupported alpha: no substitution or fallback is permitted")
    expected = case["expected"]
    require(type(expected) is dict and set(expected) == {"status", "values"},
            "Exact saved expected return required")
    require(expected["status"] == "returned" and
            type(expected["values"]) is list and len(expected["values"]) == 1,
            "One saved uint64 expected return required")
    uint64(expected["values"][0])
    return case


def admit_workload(batch, workload, rows):
    """Full batch admission, preserving the service's existing wire schema.

    This checks metadata and copied words only. A successful result does not
    attest a native execution, a Core proof, or any edge's actual producer value.
    """
    require(type(batch) is int and 0 <= batch < 24, "Invalid batch")
    role = "sum" if batch < 20 else "affine"
    require(type(workload) is dict and set(workload) ==
            {"schema", "cases", "repetitions", "warmup_iterations"},
            "Exact existing workload fields required")
    require(workload["schema"] == "hepta.hia.agent.workload.v1", "Wrong workload schema")
    require(type(workload["repetitions"]) is int and workload["repetitions"] == 1 and
            type(workload["warmup_iterations"]) is int and workload["warmup_iterations"] == 0,
            "One repetition and zero warmup only")
    cases = workload["cases"]
    require(type(cases) is list and len(cases) == 188 and
            type(rows) is list and len(rows) == 188, "Exactly 188 cases and MAP rows")
    for local, (case, row) in enumerate(zip(cases, rows)):
        admit_case(role, case)
        require(type(row) is dict, "MAP row must be an object")
        expected_route = route(row.get("global_case"))
        require(expected_route["batch"] == batch and
                expected_route["case_in_batch"] == local, "Global role permutation mismatch")
        for key, value in expected_route.items():
            require(type(row.get(key)) is type(value) and row[key] == value,
                    "MAP route field mismatch: " + key)
        words = row.get("arguments_decimal_strings")
        require(type(words) is list and len(words) == 5, "Five decimal MAP words")
        require([decimal_uint64(x) for x in words] == case["arguments"][:5],
                "MAP argument words changed")
        require(type(row.get("mode_boolean")) is bool and
                row["mode_boolean"] is case["arguments"][5], "MAP mode changed")
        require(decimal_uint64(row.get("expected_u64_decimal_string")) ==
                case["expected"]["values"][0], "Saved expected word changed")
    return {"schema": "ndu.q13.split.closed-call-admission.v2", "batch": batch,
            "role": role, "cases": 188, "arguments_rewritten": 0,
            "native_execution_asserted": False}
