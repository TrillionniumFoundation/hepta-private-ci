"""Preserve a completed generic interval before one optional fixed-HOLD attempt.

This is a synchronous research composition for the already bounded model.
The returned decision has no RunStart, owner, scorer or effect authority.
"""
from dataclasses import dataclass, fields
from fractions import Fraction as F
import threading
import time
import traceback

from research.cell_system_audit_20261223.discounted_tail_v1.discounted_tail import plan as generic_plan
from research.cell_system_audit_20261223.finite_future_v1.finite_future import COST, MAX_BITS
from research.cell_system_audit_20261223.hold_policy_tail_v1.hold_discounted import HoldDiscountedPlan
from research.cell_system_audit_20261223.hold_residual_budget_v1.counted_hold import (
    _Meter, _attempt, attempt_hold,
)

POST_RESERVE, FAILURE_TRIGGER_RESERVE = 64, 1
ADMISSION_CHECKPOINTS = (
    "positive_mass", "interval_0", "interval_1", "interval_2",
    "generic_candidate", "budget_partition",
)
KAPPA = len(ADMISSION_CHECKPOINTS)
SOURCE_CONTRACT = (
    "hold-residual-budget-v1",
    "generic:a771292f43b0ac5740e55f87b28a4e6985c3dfe57000849fcc5f23043bb9c91e",
    "bounded:1147d8bd8ea6292bbdce502aa8768b11dfdeefdaffea0cf18344633d2dc1cb54",
    "hold:78ae7cac75773b010b58716fafaca87fef9813e5ae99810e0c8ba6315939dd93",
)
_OWNED = object()


@dataclass(frozen=True)
class Request:
    model: object
    belief: object
    memory: object
    payload: int
    future_steps: int = 0
    discount: F = F(1, 2)
    cost: F = COST
    root_mass: F = F(1)
    epsilon: F = F(0)
    max_expansions: int = 4096
    max_nodes: int = 100000
    max_work: int = 1000000

    @property
    def semantic_context(self):
        return (self.model, self.belief, self.memory, self.payload,
                self.future_steps, self.discount, self.cost, self.root_mass)

    @property
    def resource_contract(self):
        return (self.max_expansions, self.max_nodes, self.max_work, MAX_BITS)


class _Once:
    def __init__(self):
        self.lock, self.used = threading.Lock(), False

    def claim(self):
        with self.lock:
            if self.used:
                raise ValueError("optional refinement already attempted; no retry")
            self.used = True


@dataclass(frozen=True, init=False)
class CompletedGeneric:
    request: Request
    result: object
    generic_work_units: int
    generic_timing: tuple
    contract: tuple
    _once: object
    _owner: object

    def __init__(self, *args, **kwargs):
        raise TypeError("use complete_generic; arbitrary completed values are not accepted")

    def __reduce__(self):
        raise TypeError("completion ownership is local, not deserializable")


@dataclass(frozen=True)
class RefinementOutcome:
    base: object
    selected: object
    refinement_status: str
    hold_receipt: object | None
    merge_receipt: object | None
    accounting: tuple
    admission_checkpoints: tuple
    host_checkpoints: tuple
    error: str | None
    host_wall_ns: int
    host_cpu_ns: int
    authority: str = "none"


def complete_generic(request):
    """The original call gets the original B and epsilon, once, with no reserve."""
    if type(request) is not Request:
        raise ValueError("one immutable request")
    started, cpu = time.perf_counter_ns(), time.process_time_ns()
    base = generic_plan(**{field.name: getattr(request, field.name) for field in fields(Request)})
    timing = (("call_wall_ns", time.perf_counter_ns()-started),
              ("call_cpu_ns", time.process_time_ns()-cpu))
    work = dict(base.counters)["total_work_units"]
    if base.semantic_context != request.semantic_context or not 0 <= work <= request.max_work:
        raise ArithmeticError("unexpected generic completion contract")
    completed = object.__new__(CompletedGeneric)
    values = dict(request=request, result=base, generic_work_units=work, generic_timing=timing,
                  contract=(request.semantic_context, request.epsilon,
                            request.resource_contract, SOURCE_CONTRACT),
                  _once=_Once(), _owner=_OWNED)
    for name, value in values.items():
        object.__setattr__(completed, name, value)
    return completed

def _merge(completed, hold, meter):
    """Same positive-mass arithmetic/checkpoint order as the old HOLD merger."""
    base, request = completed.result, completed.request
    stats, charge, checked = meter.stats, meter.charge, meter.checked
    lower, upper = base.lower, []
    for lo, old, policy in zip(lower, base.upper, hold.costs, strict=True):
        charge("comparisons")
        value = checked(min(old, policy))
        charge("comparisons")
        if value < lo:
            raise ArithmeticError("fixed-policy upper lies below valid lower")
        upper.append(value)
    candidate, minimum_index = 0, 0
    for index in (1, 2):
        charge("comparisons")
        if upper[index] < upper[candidate]:
            candidate = index
        charge("comparisons")
        if lower[index] < lower[minimum_index]:
            minimum_index = index
    gap = checked(upper[candidate]-lower[minimum_index])
    exact = True
    for index in range(3):
        if index == candidate:
            continue
        charge("comparisons")
        exact &= (upper[candidate] < lower[index] if index < candidate
                  else upper[candidate] <= lower[index])
    if exact:
        status, action, regret = "exact_action", candidate, F(0)
    else:
        regret = checked(gap/request.root_mass)
        threshold = checked(request.epsilon*request.root_mass)
        charge("comparisons")
        accepted = bool(request.epsilon) and gap <= threshold
        status, action = ("epsilon_action", candidate) if accepted else ("unresolved", None)
    repeated = checked(regret/checked(1-request.discount))
    hold_stats, generic_stats = dict(hold.counters), dict(base.counters)
    counters = dict(generic_budget=request.max_work,
                    generic_work_units=completed.generic_work_units,
                    hold_work_units=hold_stats["work_units"], orchestration_work_units=KAPPA,
                    post_work_units=stats["work_units"], post_reserved_units=POST_RESERVE,
                    scalar_checks=stats["scalar_checks"], comparisons=stats["comparisons"],
                    total_work_units=completed.generic_work_units+KAPPA+hold_stats["work_units"]+stats["work_units"],
                    peak_checked_scalar_bits=max(stats["peak_checked_scalar_bits"],
                                                 hold_stats["peak_checked_scalar_bits"],
                                                 generic_stats["peak_checked_scalar_bits"]))
    return HoldDiscountedPlan(status, action, candidate, tuple(lower), tuple(upper), gap,
                              regret, repeated, True, base, hold, base.semantic_context,
                              tuple(sorted(counters.items())))

def try_hold_refinement(completed):
    """Claim one local optional attempt; no new context/epsilon/budget arguments.

    Admission/ownership and reporting are separately measured host overhead.
    Six declared numerical checks are charged only for an admitted attempt.
    A work failure keeps its cap+1 triggering count. Cancellation is not caught.
    """
    started, cpu = time.perf_counter_ns(), time.process_time_ns()
    if type(completed) is not CompletedGeneric or completed._owner is not _OWNED:
        raise ValueError("locally owned generic completion required")
    completed._once.claim()
    base, request = completed.result, completed.request
    budget, generic_work = completed.contract[2][2], completed.generic_work_units
    selected, status, error = base, "internal_error", None
    hold_receipt = merge_receipt = None
    admitted, host, hold_cap = [], ["owner_and_once"], 0

    def finish():
        nonlocal selected, status, error
        hold_work = dict(hold_receipt.counters)["work_units"] if hold_receipt else 0
        merge_work = dict(merge_receipt.counters)["work_units"] if merge_receipt else 0
        total = generic_work + len(admitted) + hold_work + merge_work
        if total > budget:
            selected, status = base, "internal_error"
            error = (error or "") + "\nactual declared counter exceeded original budget"
        accounting = dict(original_budget=budget, generic_work_units=generic_work,
                          orchestration_work_units=len(admitted), hold_work_units=hold_work,
                          merge_work_units=merge_work, total_work_units=total,
                          remaining_units=budget-total, budget_respected=total <= budget,
                          hold_cap=hold_cap, post_reserved_units=POST_RESERVE,
                          failure_trigger_reserved_units=FAILURE_TRIGGER_RESERVE,
                          orchestration_reserved_units=KAPPA,
                          admission_host_units_outside_numeric_budget=len(host))
        return RefinementOutcome(base, selected, status, hold_receipt, merge_receipt,
                                 tuple(sorted(accounting.items())), tuple(admitted), tuple(host),
                                 error, time.perf_counter_ns()-started, time.process_time_ns()-cpu)

    try:
        host.append("sealed_request_and_source_contract")
        if completed.contract != (request.semantic_context, request.epsilon,
                                   request.resource_contract, SOURCE_CONTRACT):
            raise ArithmeticError("sealed context, epsilon, limits or source changed")
        host.append("generic_context_and_work")
        if base.semantic_context != completed.contract[0] or (
                dict(base.counters)["total_work_units"] != generic_work
                or not 0 <= generic_work <= budget):
            raise ArithmeticError("retained generic identity or accounting changed")
        host.append("outer_status_and_residual_gate")
        if base.status in ("exact_action", "formal_zero"):
            status = "skipped_already_decided"
            return finish()
        if budget-generic_work < KAPPA+POST_RESERVE+FAILURE_TRIGGER_RESERVE+1:
            status = "skipped_budget"
            return finish()
        hold_cap = budget-generic_work-KAPPA-POST_RESERVE-FAILURE_TRIGGER_RESERVE
        checks = (
            lambda: base.positive_mass and bool(request.root_mass),
            *(lambda index=index: len(base.lower) == len(base.upper) == 3
              and F(0) <= base.lower[index] <= base.upper[index] for index in range(3)),
            lambda: base.candidate in (0, 1, 2)
            and ((base.status == "unresolved" and base.action is None)
                 or (base.status == "epsilon_action" and base.action == base.candidate)),
            lambda: hold_cap >= 1
            and generic_work+KAPPA+POST_RESERVE+FAILURE_TRIGGER_RESERVE+hold_cap == budget,
        )
        for name, check in zip(ADMISSION_CHECKPOINTS, checks, strict=True):
            admitted.append(name)
            if not check():
                raise ArithmeticError("admission invariant: " + name)
        hold_receipt = attempt_hold(request.model, request.belief, request.memory, request.payload,
                                    request.discount, request.cost, root_mass=request.root_mass,
                                    max_work=hold_cap)
        if hold_receipt.status != "complete":
            status = hold_receipt.status
            error = hold_receipt.error_traceback
            return finish()
        hold = hold_receipt.value
        host.append("complete_hold_context")
        if hold.semantic_context != (request.model, request.belief, request.memory, request.payload,
                                     request.discount, request.cost, request.root_mass):
            raise ArithmeticError("fixed-policy semantic context changed")
        meter = _Meter(POST_RESERVE, "merge")
        meter.stats["comparisons"] = 0
        merge_receipt = _attempt(meter, lambda: _merge(completed, hold, meter))
        if merge_receipt.status != "complete":
            status, error = merge_receipt.status, merge_receipt.error_traceback
            return finish()
        candidate = merge_receipt.value
        host.append("complete_atomic_replacement")
        if (candidate.semantic_context != base.semantic_context or candidate.lower != base.lower
                or not all(lo <= new <= old for lo, new, old in
                           zip(base.lower, candidate.upper, base.upper, strict=True))
                or candidate.candidate_gap_upper > base.candidate_gap_upper):
            raise ArithmeticError("completed refinement is not a contained interval")
        selected, status = candidate, "complete"
    except Exception:
        selected, status, error = base, "internal_error", traceback.format_exc()
    return finish()




