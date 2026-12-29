"""One exact numeric QP using one actual owned natural400 readout row.

The complete cohort is evaluated later. No multi-row feasibility or global
shared-head optimum follows from this conditional single-row projection.
"""
from fractions import Fraction as Q
from hashlib import sha256
import struct
import natural400_core as core
from head_edit_contracts import FeatureRow
from head_constraint_builder import numeric_qp
from head_edit_certificates import Budget, Solution, Farkas, verify_solution, verify_farkas
from head_single_projection import numeric_single
from head_edit_materialize import row_words, apply_single_feature_edits
from nhp_contract import ROW, MODE, OFFSET, GUARD, METRIC, INDICES
from nhp_owner import with_head, change_report

def feature_and_target(tree, batch, targets):
    if type(tree) is not core.Tree: raise TypeError("Actual live core Tree required")
    tree.validate(); batch.validate()
    if (not tree.static or set(tree.nodes) != {()} or len(tree.packets) != 8
            or tree.input_tape.embedding.tobytes() != batch.embedding.tobytes()
            or tuple(p.identity for p in tree.packets) != tuple(p.identity for p in batch.packets)):
        raise ValueError("Actual complete matching static training tree required")
    packet = tree.packets[ROW]
    if OFFSET not in packet.memories[MODE].missing:
        raise ValueError("Fixed coordinate must be input-admitted missing")
    if type(targets) is not tuple or len(targets) != 8:
        raise ValueError("Complete post-generation original training targets required")
    integer_targets = tuple(t[MODE][1][OFFSET] for t in targets)
    if any(type(v) is not int or not 0 <= v <= 255 for v in integer_targets):
        raise ValueError("Eight original RGB target integers required")
    node = tree.nodes[()]
    words = node.readout_tape.output[ROW].tobytes(order="C")
    binding = (tree.owner.identity, tree.identity, node.state_identity,
               node.readout_tape.identity, node.head_tape.identity, packet.identity,
               batch.identity, INDICES[ROW], MODE, OFFSET)
    row = FeatureRow("natural400_"+sha256(repr(binding).encode()).hexdigest(), words)
    # These are diagnostics, not a replacement for the complete hard CE gate.
    all_words = tuple(node.readout_tape.output[i].tobytes() for i in range(8))
    exact = tuple(tuple(Q.from_float(x) for x in struct.unpack("<16d", raw))
                  for raw in all_words)
    collisions = tuple({"left_row": i, "right_row": j,
                        "same_f64_words": all_words[i] == all_words[j],
                        "same_exact_real_features": exact[i] == exact[j],
                        "different_target_integer": integer_targets[i] != integer_targets[j]}
                       for i in range(8) for j in range(i+1, 8)
                       if exact[i] == exact[j])
    return {"row": row, "target": integer_targets[ROW], "all_target_integers": integer_targets,
            "complete_feature_words": all_words, "binding": binding, "collisions": collisions,
            "real_feature_from_actual_owned_tree": True,
            "single_row_not_joint_eight_row_optimization": True}

def propose(meter, original, tree, batch, targets, budget):
    if type(budget) is not Budget: raise TypeError("Explicit retained arithmetic budget")
    data = meter.call("direct_feature_binding", feature_and_target, tree, batch, targets)
    row, target = data["row"], data["target"]
    old = row_words(original.head_owner, MODE, OFFSET)
    qp = meter.call("direct_numeric_builder", numeric_qp, MODE, OFFSET, (row,), (target,),
                    old, METRIC, kind="inner", guard=GUARD)
    solution = meter.call("direct_numeric_solver", numeric_single, qp, row, budget)
    if type(solution) is Farkas:
        certificate = meter.call("direct_farkas_check", verify_farkas, qp, solution, budget)
        return {"candidate": None, "status": "closed_inner_infeasible",
                "feature_binding": data, "problem": qp, "solution": solution,
                "certificate": certificate, "budget": budget.record(),
                "original_open_cell_or_all_head_infeasibility_claimed": False}
    if type(solution) is not Solution: raise TypeError("Declared exact QP return required")
    certificate = meter.call("direct_kkt_check", verify_solution, qp, solution, budget)
    spec = {"mode": MODE, "offset": OFFSET, "target": target, "guard": GUARD,
            "diagonal": METRIC, "solution": solution}
    edited = meter.call("direct_materialize", apply_single_feature_edits,
                        original.head_owner, row, batch.packets[ROW], (spec,), (), budget)
    candidate = with_head(original, edited["owner"])
    report = meter.call("direct_owner_change", change_report, original, candidate)
    if not report["passed"]: raise AssertionError("Unselected original parameter word changed")
    return {"candidate": candidate, "status": "candidate_materialized", "feature_binding": data,
            "problem": qp, "solution": solution, "certificate": certificate,
            "materialization": edited, "owner_change": report, "budget": budget.record(),
            "hard_pixel_or_cohort_acceptance_not_yet_performed": True}
