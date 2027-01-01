"""Four new-domain points on the latest paired multimodal API, not the old solver."""
from dataclasses import dataclass, replace
from fractions import Fraction as F
from fixed_law_head_multimodal_optimizer_v1 import (
    Modality, JointLogLeaf, ChanceNode, PaidSupport, Problem, evaluate_at,
)


@dataclass(frozen=True)
class PointCase:
    name: str
    problem: object
    weights: tuple
    expected_exception: str | None = None


def cases():
    floor = F(585, 1 << 22)
    row = (floor, 1 - floor)
    reverse = tuple(reversed(row))
    modalities = tuple(Modality("m" + str(m), ("label0", "label1"),
        ("context0",), ((row, reverse),)) for m in range(2))
    problem = Problem("head-floor.joint", "fixed-paired-law", "same-paid-catalog",
        "fixed-half-half-utility", ("model0", "model1"), modalities,
        (F(1, 2), F(1, 2)), (JointLogLeaf("paired.0", (0, 0), (0, 0)),),
        (PaidSupport(3, (F(0),)),))
    internal = replace(problem, task_id="head-floor.zero-edge",
        nodes=(problem.nodes[0], JointLogLeaf("paired.1", (0, 0), (1, 1)),
               ChanceNode((0, 1), (F(1), F(0)))),
        supports=(PaidSupport(3, (F(0), F(0), F(1, 32))),))
    too_low = (F(2339, 1 << 24), 1 - F(2339, 1 << 24))
    below = replace(problem, modalities=(replace(modalities[0],
        predictions=((too_low, reverse),)), modalities[1]))
    not_normalized = replace(problem, modalities=(replace(modalities[0],
        predictions=(((floor, F(1)), reverse),)), modalities[1]))
    return (
        PointCase("P25_joint_floor_gradient", problem, (F(1), F(0))),
        PointCase("P26_zero_edge_paid_backup", internal, (F(1), F(0))),
        PointCase("R27_below_new_floor", below, (F(1), F(0)), "ValueError"),
        PointCase("R28_unnormalized_complete_row", not_normalized, (F(1), F(0)), "ValueError"),
    )


def invoke(case, *, deadline_ns):
    """One public evaluation; these are synthetic legal matrices, not head receipts."""
    if type(case) is not PointCase:
        raise TypeError("fixed PointCase required")
    return evaluate_at(case.problem, mask=3, weights=case.weights,
        operation_limit=80_000_000, deadline_ns=deadline_ns)
