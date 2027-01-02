"""Regression checks for numerically equal but differently typed action fields."""

from dataclasses import asdict, replace
from decimal import Decimal
from fractions import Fraction
import hashlib
import json

import temporal_v2_credit as tc


class IntSubclass(int):
    pass


class TupleSubclass(tuple):
    pass


class StringSubclass(str):
    pass


class FractionSubclass(Fraction):
    pass


class CreditSubclass(tc.ActionCredit):
    pass


def prior_json_subject(credit):
    """R1 wire expression, used only to construct a hostile feedback subject."""
    payload = asdict(credit)
    payload["tangent_q24_per_micro"] = [
        [v.numerator, v.denominator] for v in credit.tangent_q24_per_micro]
    wire = json.dumps(payload, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    return hashlib.sha256(b"hepta.research.temporal-v2.action-credit.v1\0" + wire).hexdigest()


def verify_identity(check):
    label = lambda name: hashlib.sha256(name.encode()).hexdigest()
    config = tc.TraceConfig(label("identity-model"), label("identity-normalization"), 1, 2, 3)
    binding = tc.RunBinding(*(label(name) for name in
                             ("header", "scope", "objective", "body", "runtime", "clock", "run")),
                            writer_epoch=1)
    run = tc.FrozenRun(config, binding, (
        tc.Tick(1, 1, label("input"), label("ndu"), (0, 1), (0, 0)),))
    original = tc.action_credit(run, 1)
    original_subject = prior_json_subject(original)
    valid_feedback = tc.Feedback(original_subject, 1, 0, (0, 1))
    result = tc.compare_tau_edit(run, replace(original), valid_feedback, 2)
    check(original.subject_digest() == original_subject, "canonical_original_subject")
    check(result["action_subject_digest"] == original_subject,
          "returned_identity_is_recomputed_original")

    cases = []
    for field in ("sequence", "monotonic_micros"):
        for name, value in (("bool", True), ("float", 1.0), ("fraction", Fraction(1)),
                            ("decimal", Decimal(1)), ("int_subclass", IntSubclass(1))):
            cases.append((field + ":" + name, replace(original, **{field: value})))
    for name, values in (
        ("bool_zero", (False, 1)), ("bool_one", (0, True)),
        ("float_zero", (0.0, 1)), ("float_one", (0, 1.0)),
        ("fraction", (Fraction(0), 1)), ("int_subclass", (0, IntSubclass(1))),
    ):
        cases.append(("output:" + name, replace(original, output_q24=values)))
    for name, value in (("bool", False), ("int", 0), ("float", 0.0),
                        ("decimal", Decimal(0)), ("fraction_subclass", FractionSubclass(0))):
        cases.append(("tangent:" + name,
                      replace(original, tangent_q24_per_micro=(value, Fraction(0)))))
    for field in ("prefix_digest", "config_digest", "binding_digest"):
        cases.append((field + ":str_subclass",
                      replace(original, **{field: StringSubclass(getattr(original, field))})))
    for field in ("output_q24", "tangent_q24_per_micro"):
        for name, values in (("list", list(getattr(original, field))),
                             ("tuple_subclass", TupleSubclass(getattr(original, field))),
                             ("empty", ())):
            cases.append((field + ":" + name, replace(original, **{field: values})))
    cases.extend([
        ("time:nan", replace(original, monotonic_micros=float("nan"))),
        ("time:infinity", replace(original, monotonic_micros=float("inf"))),
        ("credit:subclass", CreditSubclass(**asdict(original))),
    ])

    records = []
    for name, altered in cases:
        try:
            presented = prior_json_subject(altered)
            prior_wire_supported = True
        except (TypeError, ValueError, AttributeError):
            presented = original_subject
            prior_wire_supported = False
        feedback = replace(valid_feedback, action_subject_digest=presented)
        failures = []
        for operation, invoke in (
            ("subject", lambda: tc.ActionCredit.subject_digest(altered)),
            ("compare", lambda: tc.compare_tau_edit(run, altered, feedback, 2)),
        ):
            try:
                invoke()
            except ValueError as exc:
                check(True, "strict_credit_" + operation + "_refusal")
                failures.append({"operation": operation, "error": str(exc)})
            else:
                check(False, "strict_credit_" + operation + "_refusal")
        records.append({"case": name, "raw_dataclass_equal": altered == original,
                        "prior_json_supported": prior_wire_supported,
                        "presented_subject_differs": presented != original_subject,
                        "rejections": failures})

    for bad_subject in (StringSubclass(original_subject), bytes.fromhex(original_subject)):
        try:
            tc.compare_tau_edit(run, original,
                                replace(valid_feedback, action_subject_digest=bad_subject), 2)
        except ValueError:
            check(True, "strict_feedback_subject_refusal")
        else:
            check(False, "strict_feedback_subject_refusal")
    return {"scope": "Exact action-field schema and original canonical identity only",
            "original_subject_digest": original_subject,
            "valid_returned_subject_digest": result["action_subject_digest"],
            "invalid_credit_cases": records,
            "numerical_panel_changed": False,
            "owner_authentication_added": False}
