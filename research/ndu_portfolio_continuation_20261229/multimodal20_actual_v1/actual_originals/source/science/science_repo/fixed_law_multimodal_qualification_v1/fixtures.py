"""Twenty fixed source-only cases; construction and invocation need a later run gate."""
from dataclasses import dataclass, replace
from fractions import Fraction as F
from fixed_law_multimodal_optimizer_v2 import (
    Modality, JointLogLeaf, ChanceNode, PaidSupport, Problem, evaluate_at, optimize,
)


@dataclass(frozen=True)
class Case:
    name: str
    operation: str
    problem: object
    mask: int
    weights: tuple
    max_evaluations: int = 1
    operation_limit: int = 80_000_000
    expected_exception: str | None = None


def _modality(name, rows):
    return Modality(name, ("label0", "label1"), ("context0",), (rows,))


def _problem(name, modalities, eta, models=("bundle0", "bundle1")):
    leaf = JointLogLeaf(name + ".scenario0", (0,) * len(modalities),
                        (0,) * len(modalities))
    return Problem(name, name + ".paired-law", name + ".complete-fees",
                   name + ".fixed-utility", models, modalities, eta, (leaf,),
                   (PaidSupport((1 << len(models)) - 1, (F(0),)),))


def cases():
    """Return the preregistered cases without selecting a case from any result."""
    good = (F(3, 4), F(1, 4))
    weak = (F(1, 4), F(3, 4))
    first = _modality("modality0", (good, weak))
    opposite = _modality("modality1", (weak, good))
    single = _problem("single", (first,), (F(1),))
    interior = _problem("interior", (first, opposite), (F(1, 2), F(1, 2)))
    aligned = _problem("aligned", (first, replace(first, modality_id="modality1")),
                       (F(1, 2), F(1, 2)))
    flat = _problem("flat", tuple(_modality("m" + str(i),
                    ((F(1, 2), F(1, 2)),) * 2) for i in range(4)), (F(1, 4),) * 4)
    paired_modalities = tuple(_modality("m" + str(i), (good, weak)) for i in range(2))
    paired = _problem("opposite-coupling", paired_modalities,
                      (F(1, 2), F(1, 2)))
    paired = replace(paired, nodes=(
        JointLogLeaf("opposite.0", (0, 0), (0, 1)),
        JointLogLeaf("opposite.1", (0, 0), (1, 0)),
        ChanceNode((0, 1), (F(1, 2), F(1, 2)))),
        supports=(PaidSupport(3, (F(0), F(0), F(0))),))
    coupled = replace(paired, task_id="same-coupling", law_id="same-coupling.paired-law",
        nodes=(JointLogLeaf("same.0", (0, 0), (0, 0)),
               JointLogLeaf("same.1", (0, 0), (1, 1)), paired.nodes[2]))
    zero_eta = replace(interior, task_id="zero-eta", utility_id="fixed-one-zero",
                       eta=(F(1), F(0)))
    wide_row = (F(1, 4096),) * 255 + (F(3841, 4096),)
    wide = _problem("wide256", tuple(Modality("wide" + str(i),
        tuple("c" + str(j) for j in range(256)), ("context0",), ((wide_row,),))
        for i in range(4)), (F(1, 4),) * 4, ("bundle0",))
    costed = _problem("costed", tuple(_modality("m" + str(i), (good, good))
                      for i in range(2)), (F(1, 2), F(1, 2)))
    costed = replace(costed, nodes=costed.nodes + (ChanceNode((0,), (F(1),)),),
        supports=(PaidSupport(1, (F(0), F(0))),
                  PaidSupport(2, (F(0), F(0))),
                  PaidSupport(3, (F(0), F(1, 64)))))
    positives = (
        Case("P01_single_modality", "evaluate", single, 3, (F(1, 2), F(1, 2))),
        Case("P02_joint_interior", "optimize", interior, 3, (F(1, 2), F(1, 2))),
        Case("P03_joint_boundary", "evaluate", aligned, 3, (F(1), F(0))),
        Case("P04_four_modality_tie", "evaluate", flat, 3, (F(1, 3), F(2, 3))),
        Case("P05_opposite_paired_law", "evaluate", paired, 3, (F(1), F(0))),
        Case("P06_same_paired_law", "evaluate", coupled, 3, (F(1), F(0))),
        Case("P07_zero_eta_complete_inputs", "evaluate", zero_eta, 3, (F(1, 2), F(1, 2))),
        Case("P08_four_by256_floor", "evaluate", wide, 1, (F(1),)),
        Case("P09_paid_support_choice", "optimize", costed, 3, (F(1, 2), F(1, 2)), 3),
        Case("P10_reservation_stop", "optimize", interior, 3, (F(1, 2), F(1, 2)), 1, 128),
    )
    bad_modality = replace(first, predictions=None)
    missing_model = replace(first, predictions=((good,),))
    below_floor = replace(first, predictions=(((F(1, 8192), F(8191, 8192)), weak),))
    bad_sum = replace(first, predictions=(((F(3, 4), F(3, 4)), weak),))
    malformed = (
        ("R01_negative_eta", replace(interior, eta=(F(-1, 4), F(1, 2))), "ValueError"),
        ("R02_excess_total_eta", replace(interior, eta=(F(3, 4), F(3, 4))), "ValueError"),
        ("R03_float_eta", replace(interior, eta=(0.5, F(1, 2))), "TypeError"),
        ("R04_missing_predictions", replace(interior,
             modalities=(bad_modality, opposite)), "ValueError"),
        ("R05_unpaired_leaf", replace(interior,
             nodes=(replace(interior.nodes[0], outcomes=(0,)),)), "TypeError"),
        ("R06_missing_model_bundle", replace(interior,
             modalities=(missing_model, opposite)), "ValueError"),
        ("R07_below_probability_floor", replace(interior,
             modalities=(below_floor, opposite)), "ValueError"),
        ("R08_unnormalized_row", replace(interior,
             modalities=(bad_sum, opposite)), "ValueError"),
        ("R09_negative_conditional_law", replace(paired,
             nodes=paired.nodes[:2] + (ChanceNode((0, 1), (F(-1, 2), F(3, 2))),)),
             "ValueError"),
        ("R10_hidden_terminal_fee", replace(interior,
             supports=(PaidSupport(3, (F(1, 64),)),)), "ValueError"),
    )
    negatives = tuple(Case(name, "evaluate", problem, problem.supports[0].mask,
        (F(1),) if len(problem.model_ids) == 1 else (F(1, 2), F(1, 2)),
        expected_exception=error) for name, problem, error in malformed)
    return positives + negatives


def invoke(case, *, deadline_ns):
    """One public entry per case. This is not a retention or supervision runner."""
    if type(case) is not Case:
        raise TypeError("the exact fixed Case type is required")
    kwargs = dict(operation_limit=case.operation_limit, deadline_ns=deadline_ns)
    if case.operation == "optimize":
        return optimize(case.problem, tolerance=F(1, 1 << 40),
                        max_evaluations=case.max_evaluations, **kwargs)
    if case.operation == "evaluate":
        return evaluate_at(case.problem, mask=case.mask, weights=case.weights, **kwargs)
    raise ValueError("unknown fixed case operation")
