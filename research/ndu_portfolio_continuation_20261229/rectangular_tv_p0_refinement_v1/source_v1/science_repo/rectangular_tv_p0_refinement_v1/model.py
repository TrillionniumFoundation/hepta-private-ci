"""Construct all rows together; original P0 consumer rechecks complete feasibility."""
from dataclasses import replace
from joint_bounded_dag_v1.contract import need
from tv104_joint_bounded_dag_v1 import TVChance
from tv104_p256_adapter_v1 import CommonDenominatorLaw
from .contract import RowSelection, ModelBinding


def assemble(baseline, trace):
    p, source = trace.p, baseline.bound.source
    records = trace.step("refine_extrema_index",
                         lambda: dict(baseline.bound.extrema_rows),
                         2 * len(baseline.bound.extrema_rows) + 1)
    expected = trace.step("refine_full_row_axis", lambda: tuple(
        i for i, node in enumerate(source.nodes) if type(node) is TVChance),
        len(source.nodes))
    trace.step("refine_complete_rows", lambda: need(
        len(records) == len(baseline.bound.extrema_rows)
        and tuple(sorted(records)) == expected, "COMPLETE_EXTREMA_ROWS"),
        len(source.nodes))
    for index, node in enumerate(source.nodes):
        if type(node) is TVChance:
            record = records[index]
            law, prepared = node.law, record["prepared_law"]

            def verify():
                need(type(prepared) is CommonDenominatorLaw
                    and record["source"] is law
                    and record["row_result"] is not None
                    and record["row_result"].law is prepared,
                    "PREPARED_ROW_SOURCE")
                need((prepared.scope, prepared.counts, prepared.sample_count,
                    prepared.radius_numerator, prepared.radius_denominator,
                    prepared.denominator) == (law.scope, law.counts, law.sample_count,
                    law.radius_numerator, law.radius_denominator, law.denominator),
                    "UNCERTAINTY_SET_CHANGED")
                need(record["expected_scope"] == prepared.scope
                    and prepared.scope.child_ids == node.children
                    and prepared.numerators == tuple(record["scaled_numerators"]),
                    "PREPARED_ROW_AXIS")
            trace.step("refine_row_binding", verify, 32 + 8 * len(node.children),
                       arguments=(index, law, prepared))

            def append_row():
                p.row_selections.append(RowSelection(index, law, prepared,
                    record["expected_scope"], record["row_result"], record["kernel_result"]))
                replacement = TVChance(node.children, prepared)
                p.replacement_nodes.append(replacement)
                return replacement
            trace.step("refine_append_row", append_row, 8, arguments=(index,))
        else:
            trace.step("refine_unchanged_node",
                       lambda: p.replacement_nodes.append(node), 1, arguments=(index,))

    def finish():
        problem = replace(source, nodes=tuple(p.replacement_nodes))
        p.model = ModelBinding(baseline.bound, problem, tuple(p.row_selections))
        return p.model
    return trace.step("refine_complete_model", finish, len(source.nodes) + 8)
