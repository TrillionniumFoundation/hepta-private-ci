"""Fixed exact-reference entry for a future bound owner; not executed here."""
from division_rne import Budget, division_word, positive_denominator_leaf


def run_fixed_menu(menu, publish):
    """publish(kind, row) must durably retain the owner's original event.

    The caller freezes the exact JSON bytes, runs this function once, and must
    stop on complete=false. The callback is evidence IO, never a value oracle.
    """
    budget = Budget()
    report = {"schema": "ndu.hia-fp64-division.reference-actual.v1",
              "complete": False, "rows": [], "first_error": None,
              "late_errors": [], "native_calls": 0, "model_calls": 0}
    current = None
    try:
        if (menu["schema"] != "ndu.hia-fp64-division.fixed-reference-menu.v1"
                or len(menu["cases"]) != 48
                or len({row["id"] for row in menu["cases"]}) != 48):
            raise ValueError("exact bounded menu shape")
        for row in menu["cases"]:
            for field in ("numerator_hex", "denominator_hex", "raw_expected_hex"):
                if len(row[field]) != 16 or any(c not in "0123456789abcdef" for c in row[field]):
                    raise ValueError("canonical u64 hex field")
            a = int(row["numerator_hex"], 16)
            b = int(row["denominator_hex"], 16)
            expected = int(row["raw_expected_hex"], 16)
            current = {"id": row["id"], "declared": dict(row),
                       "raw_started": False, "raw_completed": False,
                       "checked_started": False, "checked_completed": False,
                       "passed": False}
            report["rows"].append(current)
            current["raw_started"] = True
            publish("division_reference_raw_intent", dict(current))
            actual, raw_audit = division_word(a, b, budget)
            current.update(raw_completed=True, raw_audit=raw_audit)
            publish("division_reference_raw_return", dict(current))
            if actual != expected:
                raise AssertionError("raw division differs from fixed literal: " + row["id"])
            current["checked_started"] = True
            publish("division_reference_checked_intent", dict(current))
            status, result, checked_audit = positive_denominator_leaf(a, b, budget)
            current.update(checked_completed=True, checked_status=status,
                           checked_result_hex=None if result is None else f"{result:016x}",
                           checked_audit=checked_audit)
            publish("division_reference_checked_return", dict(current))
            if (status != row["positive_core_status"]
                    or (result != expected if status == 0 else result is not None)):
                raise AssertionError("positive-denominator contract mismatch: " + row["id"])
            current["passed"] = True
        if budget.calls != 76:
            raise AssertionError("fixed 48 raw + 28 admitted checked calls")
        report["complete"] = True
    except BaseException as error:
        report["first_error"] = {"type": type(error).__name__, "message": str(error)}
        report["counts"] = {"oracle_calls": budget.calls, "operations": budget.operations,
                            "max_integer_bits": budget.max_bits}
        if current is not None:
            current["error"] = dict(report["first_error"])
        try:
            publish("division_reference_failure", report)
        except BaseException as late:
            report["late_errors"].append({"type": type(late).__name__, "message": str(late)})
    report["counts"] = {"oracle_calls": budget.calls, "operations": budget.operations,
                        "max_integer_bits": budget.max_bits}
    return report
