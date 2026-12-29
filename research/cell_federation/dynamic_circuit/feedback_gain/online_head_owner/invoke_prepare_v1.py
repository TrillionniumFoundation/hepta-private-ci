"""Bounded original inputs for one actual native invocation."""
from research.cell_federation.memory_router_adapter.io_bound import write_new
from research.cell_federation.memory_router_adapter.records import decoded, encoded, require
from .records_v1 import Model, Q, WITNESS_QUERY


def prepare(directory, execution, operation, models, query, anchor, frontier):
    require(operation in ("anchor", "readout", "compare"), "editable_native_operation")
    require(type(models) is dict and set(models) ==
            ({"active", "candidate"} if operation == "compare" else {"initial"})
            and all(type(model) is Model for model in models.values()),
            "editable_complete_native_model_roles")
    require(type(query) is bytes and len(query) == 16
            and all(-4096 <= int.from_bytes(query[i:i+2], "little", signed=True) <= 4096
                    for i in range(0, 16, 2)), "editable_actual_eight_word_query")
    endpoints, wire = {}, {}
    for role, model in models.items():
        endpoint = model.endpoint(query)
        artifact, manifest = directory/(role+".artifact.bin"), directory/(role+".manifest.json")
        write_new(artifact, endpoint.artifact, len(endpoint.artifact))
        write_new(manifest, endpoint.manifest, 32768)
        write_new(directory/(role+".selected.raw"), endpoint.selected_json, 16384)
        write_new(directory/(role+".query.bin"), query, 16)
        endpoints[role], wire[role] = endpoint, endpoint.wire(artifact, manifest)
    if operation == "compare":
        require(query == WITNESS_QUERY and type(anchor) is tuple and len(anchor) == 4
                and all(type(x) is int and -Q <= x <= Q for x in anchor),
                "editable_actual_comparison_anchor")
        arguments = dict(source=wire["active"], candidate=wire["candidate"],
            source_model_identity=models["active"].identity,
            candidate_model_identity=models["candidate"].identity,
            expected_frontier=frontier, anchor_q24=anchor)
    else:
        require(anchor is None and frontier is None, "editable_single_scope")
        arguments = dict(endpoint=wire["initial"], model_identity=models["initial"].identity)
    request = encoded(dict(schema="hepta.editable-feedback.builder.request.v1",
        execution_id=execution, payload=dict(operation=operation, arguments=arguments)))+b"\n"
    write_new(directory/"REQUEST.json", request, 65536)
    return request, endpoints
