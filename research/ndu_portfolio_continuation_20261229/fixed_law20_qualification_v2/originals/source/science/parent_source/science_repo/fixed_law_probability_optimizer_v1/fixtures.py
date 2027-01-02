"""Twenty preregistered synthetic cases; constructing them is not part of source review."""
from dataclasses import dataclass, replace
from fractions import Fraction as F
from .contract import Problem, LogLeaf, ChanceNode, PaidSupport

TOLERANCE = F(1, 1 << 40)


@dataclass(frozen=True)
class Case:
    name: str
    kind: str
    problem: Problem
    max_evaluations: int = 1
    operation_limit: int = 80_000_000
    mask: int = 3
    weights: tuple = (F(1, 2), F(1, 2))
    expected_exception: str | None = None


def _base(supports=(3,), costs=None):
    costs = {} if costs is None else costs
    nodes = (LogLeaf(0, 0), LogLeaf(0, 1),
             ChanceNode((0, 1), (F(1, 2), F(1, 2))))
    table = (((F(3, 4), F(1, 4)), (F(1, 4), F(3, 4))),)
    paid = tuple(PaidSupport(mask, (F(0), F(0), costs.get(mask, F(0))))
                 for mask in supports)
    return Problem("synthetic-fixed-task", "synthetic-fixed-law", "synthetic-paid-catalog",
        ("label0", "label1"), ("model0", "model1"), table, nodes, paid)


def cases():
    base = _base()
    duplicate = (((F(1, 2), F(1, 2)), (F(1, 2), F(1, 2))),)
    shared_nodes = (LogLeaf(0, 0), LogLeaf(0, 1),
        ChanceNode((0, 1), (F(1, 3), F(2, 3))),
        ChanceNode((0, 2), (F(0), F(1))))
    shared = replace(base, nodes=shared_nodes,
        supports=(PaidSupport(3, (F(0), F(0), F(1, 128), F(1, 128))),))
    three_table = (
        ((F(3, 4), F(1, 4)), (F(1, 4), F(3, 4)), (F(1, 2), F(1, 2))),
        ((F(5, 8), F(3, 8)), (F(3, 8), F(5, 8)), (F(1, 2), F(1, 2))))
    three = Problem("synthetic-three", "synthetic-law", "synthetic-fees",
        ("label0", "label1"), ("model0", "model1", "model2"), three_table,
        (LogLeaf(0, 0), LogLeaf(0, 1), LogLeaf(1, 1),
         ChanceNode((0, 1, 2), (F(1, 4), F(1, 4), F(1, 2)))),
        (PaidSupport(7, (F(0), F(0), F(0), F(1, 128))),))
    declared = (
        Case("P01_interior", "optimize", base),
        Case("P02_boundary", "optimize",
             replace(base, nodes=base.nodes[:2] + (ChanceNode((0, 1), (F(1), F(0))),)), 8),
        Case("P03_degenerate_tie", "optimize", replace(base, predictions=duplicate)),
        Case("P04_paid_support", "optimize",
             replace(_base((1, 2, 3), {1: F(1, 128), 2: F(1, 64), 3: F(1, 32)}),
                     predictions=duplicate), 3),
        Case("P05_unvisited_upper", "optimize", _base((1, 2, 3)), 1),
        Case("P06_no_evaluation", "optimize", _base((1, 2, 3)), 0),
        Case("P07_shared_zero_history", "optimize", shared, 2),
        Case("P08_reservation_stop", "optimize", base, 1, 4096),
        Case("P09_context_and_risk", "optimize", three, 3),
        Case("P10_boundary_point", "point", _base((3,), {3: F(1, 32)}),
             weights=(F(1), F(0))),
        Case("R01_unnormalized_prediction", "optimize",
             replace(base, predictions=(((F(3, 4), F(1, 2)), base.predictions[0][1]),)),
             expected_exception="ValueError"),
        Case("R02_below_floor", "optimize",
             replace(base, predictions=(((F(1), F(0)), base.predictions[0][1]),)),
             expected_exception="ValueError"),
        Case("R03_unnormalized_law", "optimize",
             replace(base, nodes=base.nodes[:2] + (ChanceNode((0, 1), (F(1), F(1))),)),
             expected_exception="ValueError"),
        Case("R04_unknown_fee", "optimize",
             replace(base, supports=(PaidSupport(3, None),)), expected_exception="TypeError"),
        Case("R05_self_child", "optimize",
             replace(base, nodes=base.nodes[:2] + (ChanceNode((0, 2), (F(1, 2), F(1, 2))),)),
             expected_exception="ValueError"),
        Case("R06_float_prediction", "optimize",
             replace(base, predictions=(((0.5, F(1, 2)), base.predictions[0][1]),)),
             expected_exception="TypeError"),
        Case("R07_unobserved_online", "optimize",
             replace(base, information_scope="ONLINE_UNOBSERVED"), expected_exception="ValueError"),
        Case("R08_bad_weight_sum", "point", base, weights=(F(1, 2), F(1, 4)),
             expected_exception="ValueError"),
        Case("R09_absent_support", "point", base, mask=1, weights=(F(1), F(0)),
             expected_exception="ValueError"),
        Case("R10_preexpired", "expired", base, expected_exception="OptimizationDeadline"),
    )
    return tuple(replace(c, problem=replace(c.problem, task_id="synthetic-task/" + c.name,
        law_id="synthetic-law/" + c.name, fee_catalog_id="synthetic-fees/" + c.name))
        for c in declared)


def invoke(case, deadline_ns):
    from .optimizer import optimize, evaluate_at
    if case.kind == "point":
        return evaluate_at(case.problem, mask=case.mask, weights=case.weights,
            operation_limit=case.operation_limit, deadline_ns=deadline_ns)
    return optimize(case.problem, tolerance=TOLERANCE, max_evaluations=case.max_evaluations,
        operation_limit=case.operation_limit, deadline_ns=0 if case.kind == "expired" else deadline_ns)
