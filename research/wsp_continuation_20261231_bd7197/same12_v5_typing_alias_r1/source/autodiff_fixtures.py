"""Nine predeclared dyadic reverse-graph checks. Hand-written oracles, no solver."""
import struct
from .rational import need
from .reverse_graph import Graph, supervised_graph

CASES = (
    {"id":"ADD","inputs":("0x1p+1","0x1.8p+1"),"value":"0x1.4p+2","gradient":("0x1p+0","0x1p+0"),"ops":1,"edges":2},
    {"id":"SUB","inputs":("0x1p+1","0x1.8p+1"),"value":"-0x1p+0","gradient":("0x1p+0","-0x1p+0"),"ops":1,"edges":2},
    {"id":"MUL","inputs":("0x1p+1","0x1.8p+1"),"value":"0x1.8p+2","gradient":("0x1.8p+1","0x1p+1"),"ops":1,"edges":2},
    {"id":"DIV","inputs":("0x1.8p+1","0x1p+1"),"value":"0x1.8p+0","gradient":("0x1p-1","-0x1.8p-1"),"ops":1,"edges":2},
    {"id":"DUPLICATED_PARENT","inputs":("0x1p+1",),"value":"0x1.8p+2","gradient":("0x1.4p+2",),"ops":2,"edges":4},
    {"id":"COMPOSED_SQUARE","inputs":("0x1.8p+1","0x1p+0"),"value":"0x1.4p+2","gradient":("0x1.8p+1","0x1p+0"),"ops":5,"edges":9},
    {"id":"ZERO_PRODUCT","inputs":("0x0p+0","0x0p+0"),"value":"0x0p+0","gradient":("0x0p+0","0x0p+0"),"ops":1,"edges":2},
    {"id":"REUSED_INTERMEDIATE","inputs":("0x1p+1","0x1.8p+1"),"value":"0x1.2p+4","gradient":("0x1.2p+3","0x1.8p+2"),"ops":3,"edges":5},
    {"id":"DOT_SQUARE_MEAN_REGULARIZER","inputs":("0x1p-1","-0x1p-1"),"value":"0x1.5p-1",
     "gradient":("-0x1.4p-1","-0x1.cp+0"),"ops":27,"edges":36},
)

def word(value):
    return struct.pack("<d", value).hex()

def build(case, graph, p):
    name = case["id"]
    if name == "ADD": return graph.add(p[0], p[1])
    if name == "SUB": return graph.sub(p[0], p[1])
    if name == "MUL": return graph.mul(p[0], p[1])
    if name == "DIV": return graph.div(p[0], p[1])
    if name == "DUPLICATED_PARENT": return graph.add(graph.mul(p[0], p[0]), p[0])
    if name == "COMPOSED_SQUARE":
        u = graph.sub(p[0], p[1])
        return graph.add(graph.div(graph.mul(u, u), 2.0), graph.mul(p[0], p[1]))
    if name == "ZERO_PRODUCT": return graph.mul(p[0], p[1])
    if name == "REUSED_INTERMEDIATE":
        u = graph.mul(p[0], p[1])
        return graph.add(u, graph.mul(u, 2.0))
    if name == "DOT_SQUARE_MEAN_REGULARIZER":
        return supervised_graph(graph, p, ((1.0,2.0),(-1.0,1.0)), (0.0,0.0), (1.0,-1.0),
                                (1.0,2.0), (0.0,0.0), 0.125)
    raise ValueError("UNKNOWN_FIXED_CASE")

def run(a, emit, save):
    for ordinal, case in enumerate(CASES, 1):
        a.mark("AD_fixed_cases_attempted", cap=9)
        emit("AD_FIXTURE_INTENT", {"ordinal": ordinal, "id": case["id"]})
        graph = Graph(a, "FIXTURE_GRAPH")
        parameters = tuple(graph.leaf(float.fromhex(v)) for v in case["inputs"])
        output = build(case, graph, parameters)
        graph.backward(output)
        gradient = tuple(graph.gradient(p) for p in parameters)
        actual = {"value_f64le_hex": word(output.value), "gradient_f64le_hex": tuple(map(word, gradient)),
                  "stats": graph.stats()}
        expected = {"value_f64le_hex": word(float.fromhex(case["value"])),
                    "gradient_f64le_hex": tuple(word(float.fromhex(v)) for v in case["gradient"]),
                    "forward_operators": case["ops"], "Jacobian_edges": case["edges"],
                    "leaves": len(parameters)}
        a.mark("AD_fixed_cases_returned")
        record = {"schema": "hepta.same12.reverse-graph-fixed-case.v5",
                  "ordinal": ordinal, "id": case["id"], "actual": actual, "expected": expected,
                  "oracle_was_hand_written_before_execution": True}
        save("AD_FIXTURE_%02d.public.json" % ordinal, record)
        emit("AD_FIXTURE_RETURN", record)  # Durable output exists before any mismatch rejection.
        need(actual["value_f64le_hex"] == expected["value_f64le_hex"]
             and actual["gradient_f64le_hex"] == expected["gradient_f64le_hex"]
             and actual["stats"]["forward_operators"] == expected["forward_operators"]
             and actual["stats"]["Jacobian_edges"] == expected["Jacobian_edges"]
             and actual["stats"]["leaves"] == expected["leaves"]
             and actual["stats"]["backward_completed"], "HAND_WRITTEN_GRAPH_ORACLE")
        a.mark("AD_fixed_cases_passed")
    need(a.counts["AD_fixed_cases_passed"] == 9
         and a.counts["FIXTURE_GRAPH_forward_operators_returned"] == 42
         and a.counts["FIXTURE_GRAPH_leaves_recorded"] == 17
         and a.counts["FIXTURE_GRAPH_backward_nodes_visited"] == 59
         and a.counts["FIXTURE_GRAPH_VJP_edge_contributions_returned"] == 64,
         "COMPLETE_NINE_CASE_OPERATION_COUNTS")
    return {"cases_passed": 9, "forward_operators": 42, "leaves": 17,
            "backwards": 9, "backward_node_visits": 59, "VJP_edges": 64,
            "original_TRAIN_decodes_in_fixture": 0, "solver_calls": 0,
            "not_a_universal_F64_derivative_error_bound": True}
