"""Lossless adapter for an already verified exact-edit minimum.

The caller must establish the solver result and its applicability to the frozen
linear system. This adapter does not verify a matrix certificate, a protected
future feature set, or permission to install a model update.
"""
from fractions import Fraction

U32 = 2**32 - 1
U64 = 2**64 - 1
COMPARISON_SCOPE = "verified_exact_minimum_squared_norm_against_budget"


def _exact_nonnegative(value):
    if isinstance(value, bool) or not isinstance(value, (int, str, Fraction)):
        raise TypeError("use an integer, rational string, or Fraction; floats are not accepted")
    result = Fraction(value)
    if result < 0:
        raise ValueError("squared norm and squared budget must be nonnegative")
    return result


def prepare_verified_solver_result(result, budget_squared=None):
    """Prepare decimal u64 words, or return an explicit no-dispatch result.

    Decimal strings avoid accidental JSON/JavaScript conversion through binary64.
    Canonical Fraction reduction takes place before checking representation bounds.
    An out-of-profile u64 tuple is still dispatchable: the native result is 3.
    Values larger than u64 are never truncated, wrapped, or converted to floats.
    """
    if result.get("schema") != "hepta.research.exact-protected-edit.v1":
        raise ValueError("unexpected exact-edit result schema")
    if result.get("arithmetic") != "exact-rational-frozen-linear-readout":
        raise ValueError("unexpected arithmetic domain")
    if result.get("constraints_feasible") is False:
        if result.get("minimum_norm_squared") is not None:
            raise ValueError("inconsistent infeasible solver result")
        return {"dispatch": False, "reason": "solver_constraints_infeasible", "arguments_decimal": None,
                "native_status": None, "comparison_scope": COMPARISON_SCOPE, "adoption_performed": False}
    if result.get("constraints_feasible") is not True:
        raise ValueError("solver feasibility was not established")
    minimum = _exact_nonnegative(result.get("minimum_norm_squared"))
    if budget_squared is None:
        budget_squared = result.get("budget_squared")
    if budget_squared is None:
        raise ValueError("an explicit squared-norm budget is required")
    budget = _exact_nonnegative(budget_squared)
    words = [minimum.numerator, minimum.denominator, budget.numerator, budget.denominator]
    record = {"minimum_norm_squared": str(minimum), "budget_squared": str(budget),
              "adoption_performed": False, "native_status": None, "comparison_scope": COMPARISON_SCOPE}
    if max(words) > U64:
        return dict(record, dispatch=False, reason="outside_u64_input_domain", arguments_decimal=None)
    return dict(record, dispatch=True, reason="ready", arguments_decimal=[str(w) for w in words],
                inside_u32_factor_profile=max(words) <= U32)


def interpret_native_status(status):
    """Interpret one native return code without expanding its proof scope."""
    if type(status) is not int or status not in (0, 1, 2, 3):
        raise ValueError("unexpected native status")
    return {
        0: "budget_exceeded_for_valid_in_profile_fractions",
        1: "within_budget_for_valid_in_profile_fractions",
        2: "invalid_zero_denominator",
        3: "outside_u32_factor_profile_not_a_mathematical_infeasibility_result",
    }[status]


def summarize_native_minimum_comparison(status):
    """A minimum-budget gate does not validate the eventual stored candidate.

    Quantization can change the effective norm and both linear residuals. The
    caller must separately run verify_stored_edit on actual old/new weights.
    """
    meaning = interpret_native_status(status)
    return {"native_status": status, "meaning": meaning, "comparison_scope": COMPARISON_SCOPE,
            "minimum_feasible": bool(status) if status in (0, 1) else None,
            "stored_edit_verification_still_required": True, "adoption_performed": False}
