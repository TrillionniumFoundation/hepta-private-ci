"""Explicit, bounded Core tick policy for isolated borrowed-buffer research.

The service constructor selects authority. A tool request may select only a
count within that authority. This record is not a capability for native code,
model adoption, wall time, memory, or the ordinary scalar VM entry point.
"""

FIELD = "max_core_steps_per_case"
DEFAULT_PROFILE = "hepta.hia.agent.borrowed-core-budget.default.v1"
RESEARCH_PROFILE = "hepta.hia.agent.borrowed-core-budget.research.v1"
POLICY_SCHEMA = "hepta.hia.agent.borrowed-core-step-policy.v1"
DEFAULT_STEPS = 10_000_000
RESEARCH_MAX_STEPS = 100_000_000


class CoreStepBudgetRejected(ValueError):
    """A selected, retained, or reported Core budget differs from its contract."""


def check_administrator_profile(profile):
    if profile is not None and not (
            type(profile) is str and profile == RESEARCH_PROFILE):
        raise CoreStepBudgetRejected("unknown administrator Core step profile")
    return profile


def checked_policy(policy):
    if policy is None:
        return None
    if (type(policy) is not dict
            or set(policy) != {"schema", "profile", FIELD}
            or type(policy["schema"]) is not str
            or policy["schema"] != POLICY_SCHEMA
            or type(policy["profile"]) is not str
            or policy["profile"] not in {DEFAULT_PROFILE, RESEARCH_PROFILE}):
        raise CoreStepBudgetRejected("Core step policy shape or identity differs")
    ceiling = (RESEARCH_MAX_STEPS if policy["profile"] == RESEARCH_PROFILE
               else DEFAULT_STEPS)
    count = policy[FIELD]
    if type(count) is not int or not 1 <= count <= ceiling:
        raise CoreStepBudgetRejected("Core step count is not an exact bounded integer")
    return {"schema": POLICY_SCHEMA, "profile": policy["profile"], FIELD: count}


def context_policy(budget, administrator_profile, foreign_buffer_exports):
    check_administrator_profile(administrator_profile)
    if type(budget) is not dict:
        raise CoreStepBudgetRejected("context budget must be an object")
    explicit = FIELD in budget
    if explicit and not foreign_buffer_exports:
        raise CoreStepBudgetRejected("Core step override requires borrowed-buffer exports")
    if not foreign_buffer_exports or (not explicit and administrator_profile is None):
        # The original default context and ledger shapes remain unchanged.
        return None
    profile = administrator_profile or DEFAULT_PROFILE
    return checked_policy({"schema": POLICY_SCHEMA, "profile": profile,
                           FIELD: budget[FIELD] if explicit else DEFAULT_STEPS})


def check_context(context, administrator_profile):
    check_administrator_profile(administrator_profile)
    if type(context) is not dict:
        raise CoreStepBudgetRejected("retained context must be an object")
    marker = "core_step_administrator_profile"
    if administrator_profile is None:
        if marker in context:
            raise CoreStepBudgetRejected("context has an unselected administrator profile")
    elif context.get(marker) != administrator_profile:
        raise CoreStepBudgetRejected("context administrator Core profile differs")
    expected = context_policy(context["budget"], administrator_profile,
                              context.get("foreign_buffer_exports", ()))
    if expected is None:
        if "core_step_policy" in context:
            raise CoreStepBudgetRejected("legacy context has an unexpected Core policy")
    elif ("core_step_policy" not in context
          or checked_policy(context["core_step_policy"]) != expected):
        raise CoreStepBudgetRejected("retained Core step policy differs from its budget")
    return expected


def steps_for_policy(policy):
    policy = checked_policy(policy)
    return DEFAULT_STEPS if policy is None else policy[FIELD]


def observation_step_ceiling(policy):
    policy = checked_policy(policy)
    return (RESEARCH_MAX_STEPS if policy is not None
            and policy["profile"] == RESEARCH_PROFILE else DEFAULT_STEPS)


def check_limit_identity(policy, max_steps):
    policy = checked_policy(policy)
    if policy is not None and (type(max_steps) is not int or max_steps != policy[FIELD]):
        raise CoreStepBudgetRejected("actual Core limit differs from selected policy")
    return policy


def check_reference_request(mode, policy, foreign_buffer_exports):
    policy = checked_policy(policy)
    if policy is not None and (mode != "reference" or not foreign_buffer_exports):
        raise CoreStepBudgetRejected("Core policy requires a borrowed reference batch")
    return policy


def require_hosted_observation_policy(policy):
    """Do not replace an explicitly selected, older native observation owner."""
    policy = checked_policy(policy)
    if policy is not None:
        from . import hia_opcodes
        from .hia_execution_observation_selection import selected_execution_observation
        if selected_execution_observation(vars(hia_opcodes)) is not None:
            raise CoreStepBudgetRejected(
                "selected native execution-observation owner does not admit this Core policy")
    return policy


def check_reference_report_policy(report, policy, cases, foreign_buffer_exports):
    """Bind a child report to the already admitted parent policy.

    This checks identity and finite tick accounting, not the truth of a child
    or compiler refinement. Existing wall/termination and snapshot gates still
    apply. Legacy batches retain their original report-validation behavior.
    """
    policy = checked_policy(policy)
    if policy is None:
        if "core_step_policy" in report:
            raise CoreStepBudgetRejected("legacy reference report introduced a Core policy")
        return
    if checked_policy(report.get("core_step_policy")) != policy:
        raise CoreStepBudgetRejected("reference report Core policy differs")
    observations = report.get("observations")
    if (type(observations) is not list or not 1 <= len(observations) <= len(cases)
            or type(report.get("completed_cases")) is not int
            or report["completed_cases"] != len(observations)
            or type(report.get("planned_cases")) is not int
            or report["planned_cases"] != len(cases)
            or report.get("native_code_executed") is not False):
        raise CoreStepBudgetRejected("reference report prefix inventory differs")
    exports = dict(foreign_buffer_exports)
    stopped = False
    for index, row in enumerate(observations):
        if type(row) is not dict or type(row.get("ledger")) is not dict:
            raise CoreStepBudgetRejected("reference row lacks a Core ledger")
        ledger = row["ledger"]
        status = row.get("status")
        if (type(status) is not str or status not in {"returned", "trapped", "budget_exceeded"}
                or ledger.get("status") != status
                or ledger.get("function") != cases[index]["function"]):
            raise CoreStepBudgetRejected("reference row outcome or function differs")
        if status == "returned":
            if "error" in ledger or row.get("values") != ledger.get("values"):
                raise CoreStepBudgetRejected("reference row values or error differ")
        else:
            error = ledger.get("error")
            key = "budget_code" if status == "budget_exceeded" else "trap_code"
            permitted = ({"steps", "heap", "calls", "host_memory"} if status == "budget_exceeded"
                         else {"user", "overflow", "division_by_zero", "bounds", "allocation"})
            if (type(error) is not dict or type(row.get(key)) is not str
                    or row[key] not in permitted or error.get("code") != row[key]):
                raise CoreStepBudgetRejected("reference row error classification differs")
        if cases[index]["function"] in exports:
            if checked_policy(ledger.get("core_step_policy")) != policy:
                raise CoreStepBudgetRejected("borrowed ledger Core policy differs")
            count = ledger.get("steps")
            if type(count) is not int:
                raise CoreStepBudgetRejected("Core tick count is not an exact integer")
            if status == "budget_exceeded" and row.get("budget_code") == "steps":
                if count != policy[FIELD] + 1:
                    raise CoreStepBudgetRejected("Core tick stop does not equal limit plus one")
            elif not 1 <= count <= policy[FIELD]:
                raise CoreStepBudgetRejected("Core ticks exceed the admitted per-case limit")
        elif "core_step_policy" in ledger:
            raise CoreStepBudgetRejected("scalar ledger acquired a borrowed Core policy")
        if status == "budget_exceeded":
            if index != len(observations) - 1:
                raise CoreStepBudgetRejected("reference report continued after a finite stop")
            stopped = True
    complete = len(observations) == len(cases) and not stopped
    if type(report.get("complete")) is not bool or report["complete"] != complete:
        raise CoreStepBudgetRejected("reference completion claim differs from the prefix")
    if not complete and not stopped:
        raise CoreStepBudgetRejected("reference prefix ended without a finite stop")
