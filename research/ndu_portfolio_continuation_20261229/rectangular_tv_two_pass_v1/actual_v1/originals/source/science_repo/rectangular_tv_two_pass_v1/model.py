"""Freeze every selected row before the complete nonleaf value/gradient pass."""
from dataclasses import replace
from tv104_p256_adapter_v1 import CommonDenominatorLaw
from tv104_joint_bounded_dag_v1.contract import Chance, TVChance
from joint_bounded_dag_v1.contract import need
from joint_bounded_dag_v1.backup import backup
from .contract import RowSelection, CompleteModelValue


def freeze_model(problem, t):
    p = t.p
    r, n = len(p.row_ids), len(problem.nodes)
    t.step("two_pass_model_catalog", lambda: need(
        tuple(p.extrema_rows) == tuple(p.row_ids), "COMPLETE_SELECTED_ROWS"), 4 * r + 8)
    for index, node in enumerate(problem.nodes):
        def preserve_node():
            if type(node) is not TVChance:
                p.replacement_nodes.append(node)
                return node
            record = p.extrema_rows[index]

            def preserve_row():
                old, prepared, enclosed = node.law, record["prepared_law"], record["row_result"]
                need(record["source"] is old and type(prepared) is CommonDenominatorLaw
                    and enclosed.law is prepared and p.laws[index] is enclosed.intervals,
                    "SELECTED_ROW_SOURCE")
                need(prepared.scope == old.scope
                    and prepared.counts == old.counts
                    and prepared.sample_count == old.sample_count
                    and prepared.radius_numerator == old.radius_numerator
                    and prepared.radius_denominator == old.radius_denominator
                    and prepared.denominator == old.denominator
                    and prepared.scope.child_ids == node.children
                    and len(prepared.numerators) == len(node.children)
                    and prepared.numerators == tuple(record["scaled_numerators"]),
                    "SELECTED_ROW_BINDING")
                selection = RowSelection(index, old, prepared, record["expected_scope"],
                                         enclosed, record["kernel_result"])
                p.row_selections.append(selection)
                return TVChance(node.children, prepared)

            selected = t.step("two_pass_model_row", preserve_row, 32 + 8 * len(node.children))
            p.replacement_nodes.append(selected)
            return selected

        t.step("two_pass_model_node", preserve_node, 8, arguments=(index,))

    def finish():
        p.model = replace(problem, nodes=tuple(p.replacement_nodes))
        need(p.model.binding is problem.binding and p.model.weights is problem.weights
            and p.model.gamma == problem.gamma and p.model.eta is problem.eta
            and p.model.paid_mask == problem.paid_mask and p.model.fees is problem.fees,
            "SELECTED_POINT_OR_FEE_CHANGED")
        return p.model

    return t.step("two_pass_model_binding", finish, 16 + n + 2 * r)


def evaluate_model(k, a, p):
    t, model = a.trace, p.model
    t.step("two_pass_complete_model_begin", lambda:
        p.completed.__setitem__("complete_models_attempted",
                               p.completed["complete_models_attempted"] + 1), 8)
    for index, node in enumerate(model.nodes):
        if type(node) in (Chance, TVChance):
            backup(index, node, p.fees[index], k, a, p)

    def finish():
        nodes = tuple(p.nodes[i] for i in range(len(model.nodes)))
        p.point = CompleteModelValue(model,
            tuple((i, p.extrema_rows[i]["row_result"]) for i in p.row_ids),
            tuple((i, p.leaves[i]) for i in range(len(model.nodes)) if i in p.leaves),
            nodes, nodes[-1][0], nodes[-1][1])
        p.completed["complete_models_completed"] += 1
        return p.point

    return t.step("two_pass_model_point", finish, 8 * len(model.nodes) + 4 * len(p.row_ids) + 32)
