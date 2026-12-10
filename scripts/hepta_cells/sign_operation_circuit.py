"""Fixed seven-role sign-task port graph, separate from any experiment driver."""

from .component_types import CellError
from .operation_edges import CellOperationPlan
from .population import LINEAGES


def sign_operation_plan(population):
    if {s.cell_id: s.lineage for s in population.cells} != {
        name.lower(): name for name in LINEAGES
    }:
        raise CellError("sign circuit requires exactly the seven named logical Cells")

    def mode(after, *, external=None, inputs=None, constants=None, context=None):
        return dict(
            after=after,
            external=external or {},
            inputs=inputs or {},
            constants=constants or {},
            context=context or {},
        )

    def route(cell, operation, port, selector, schema):
        return dict(
            source_cell=cell,
            source_mode=operation,
            source_port=port,
            selector=selector,
            schema=schema,
        )

    def constant(value, schema="json"):
        return dict(value=value, schema=schema)

    cells = {
        "perc": {
            "input": mode([None], external={"inputs": "matrix"}),
            "marker": mode(
                ["input"], constants={"inputs": constant([[0.0, 1.0]], "matrix")}
            ),
        },
        "mem": {
            "infer": mode(
                [None],
                inputs={
                    "inputs": route(
                        "perc", "input", "logits", ["output", "logits"], "matrix"
                    )
                },
            ),
        },
        "pred": {
            "observe_cue": mode(
                [None],
                inputs={
                    "observation": route(
                        "perc", "input", "logits_row", ["output", "logits", 0], "vector"
                    )
                },
                constants={
                    "operation": constant("observe"),
                    "cursor": constant(0, "number"),
                },
            ),
            "observe_marker": mode(
                ["observe_cue"],
                inputs={
                    "observation": route(
                        "perc",
                        "marker",
                        "logits_row",
                        ["output", "logits", 0],
                        "vector",
                    )
                },
                constants={
                    "operation": constant("observe"),
                    "cursor": constant(1, "number"),
                },
            ),
            "predict": mode(
                ["observe_marker", "predict"],
                constants={
                    "operation": constant("predict"),
                    "action": constant([0.0], "vector"),
                },
            ),
        },
        "ctrl": {
            "decide": mode(
                [None],
                inputs={
                    "mem_logits": route(
                        "mem", "infer", "logits_row", ["output", "logits", 0], "vector"
                    ),
                    "pred_logits": route(
                        "pred", "predict", "logits", ["output", "logits"], "vector"
                    ),
                },
            ),
        },
        "verify": {
            "check": mode(
                [None],
                inputs={
                    "action": route(
                        "ctrl", "decide", "action", ["output", "action"], "number"
                    )
                },
                context={
                    "action_partition": {"kind": "partition_digest", "cell_id": "act"},
                    "action_request": {"kind": "request_id"},
                },
            ),
        },
        "act": {
            "record": mode(
                [None],
                inputs={
                    "action": route(
                        "ctrl", "decide", "action", ["output", "action"], "number"
                    ),
                    "verify_partition": route(
                        "verify", "check", "partition", ["partition_digest"], "json"
                    ),
                    "verify_request": route(
                        "verify", "check", "request", ["request_id"], "json"
                    ),
                },
            ),
        },
        "learn": {
            "propose_mem": mode([None], constants={"cell_id": constant("mem")}),
            "propose_pred": mode(
                ["propose_mem"], constants={"cell_id": constant("pred")}
            ),
        },
    }
    return CellOperationPlan.from_record(
        dict(
            schema="hepta.cell-operation-plan.v2",
            population_digest=population.digest,
            cells=cells,
        )
    )
