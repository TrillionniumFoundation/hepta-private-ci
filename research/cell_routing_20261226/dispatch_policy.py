"""A bounded numeric reference for the source-pinned V1 router and an inert V2 graph."""
from dataclasses import dataclass
import json
from struct import pack

from head_profile import B, Head, evaluate_checked, integer, sha, stable
from prefix import require


def wire(obj):
    return json.dumps(obj, ensure_ascii=True, allow_nan=False, separators=(",", ":")).encode()


@dataclass(frozen=True)
class Policy:
    router: Head
    edges: tuple
    defer: str
    input_schema: bytes
    output_schema: bytes
    margin: int = 0

    def __post_init__(self):
        self.router.check()
        require(type(self.edges) is tuple and len(self.edges) == self.router.actions and
                all(type(e) is tuple and len(e) == 2 for e in self.edges), "branch count")
        require(integer(self.margin, 0, 2*B), "margin")
        for schema in (self.input_schema, self.output_schema):
            require(type(schema) is bytes and len(schema) == 32 and any(schema), "port")
        nodes = {self.router.cell}
        links = {self.defer}
        stable(self.defer)
        for name, h in self.edges:
            stable(name)
            h.check()
            require(name not in links and h.cell not in nodes, "duplicate")
            require(h.inputs == self.router.inputs and h.epoch == self.router.epoch and
                    h.encoder == self.router.encoder and h.actions == self.edges[0][1].actions,
                    "incompatible child")
            nodes.add(h.cell)
            links.add(name)

    @property
    def cells(self):
        return (self.router.cell,) + tuple(h.cell for _, h in self.edges)

    @property
    def candidates(self):
        return sha(b"hepta.cell-circuit.candidates.v1\0" +
                   b"".join(stable(k)+h.key for k, h in self.edges) + stable(self.defer))

    @property
    def key(self):
        return sha(b"hepta.cell-circuit.route-policy.v1\0" + self.router.key +
                   self.candidates + self.input_schema + self.output_schema + pack(">q", self.margin))

    def decide(self, name, batch):
        # This profile fixes the complete membership in addition to the Rust membership checks.
        require(batch.cells == self.cells, "frozen roster")
        scores, (stop, action) = evaluate_checked(self.router, batch)
        values = scores[:-2]
        i = values.index(max(values))
        stop |= any(values[i]-v < self.margin for j, v in enumerate(values) if j != i)
        edge = self.defer if stop else self.edges[i][0]
        roster = sha(b"hepta.cell-circuit.batch-roster.v1\0" +
                     b"".join(stable(cell) for cell in batch.cells))
        key = sha(b"hepta.cell-circuit.decision.v1\0" + self.key + action + roster +
                  stable(name) + stable(edge))
        return dict(candidate_set_digest=self.candidates.hex(), policy_digest=self.key.hex(),
                    model_receipt_digest=key.hex(), selected_edge_id=edge, propensity_micros=None)


def diagram(policy):
    """Narrow constructor in Rust field order. Only a pure numerical suggestion is reachable."""
    def port(name, schema):
        return dict(name=name, schema_digest=schema.hex())

    def node(key, role, inputs, outputs):
        return dict(node_id=key, role=role, input_ports=inputs, output_ports=outputs,
                    capability=None, idempotency_template=None)

    def edge(key, origin, target, label):
        return dict(edge_id=key, from_node=origin, from_port=label, to_node=target,
                    to_port=label, feedback_round_delay=None, condition_digest=None)

    decision = port("bound", policy.input_schema)
    result = port("result", policy.output_schema)
    nodes = [node("router", "decide", [], [decision]),
             node("suggestion", "exit_success", [result], []),
             node("defer", "exit_abstain", [decision, result], [])]
    edges = [edge(policy.defer, "router", "defer", "bound")]
    for i, (key, _) in enumerate(policy.edges):
        slot = "child-" + str(i)
        nodes.append(node(slot, "transform_guard", [decision], [result]))
        edges += [edge(key, "router", slot, "bound"),
                  edge("emit-" + str(i), slot, "suggestion", "result"),
                  edge("halt-" + str(i), slot, "defer", "result")]
    require(len({e["edge_id"] for e in edges}) == len(edges), "edge namespace")
    nodes.sort(key=lambda n: n["node_id"])
    edges.sort(key=lambda e: e["edge_id"])
    bundle = sha(b"shadow.dispatch.parameters.v1\0" + policy.router.key + policy.candidates)
    resources = sha(b"shadow.dispatch.cost.v1\0" + pack(">QQQ", policy.router.inputs,
                    policy.router.actions, policy.edges[0][1].actions))
    graph = dict(circuit_id="shadow-" + policy.key.hex(), version=1, predecessor_digest=None,
                 compatibility_source_digest=None, entry_node="router", nodes=nodes, edges=edges,
                 capability_set=[], route_policy_digest=policy.key.hex(),
                 parameter_bundle_digest=bundle.hex(), resource_profile_digest=resources.hex(),
                 max_rounds=1, max_activations=3)
    graph["definition_digest"] = sha(wire(dict(schema_version=2, **graph))).hex()
    return graph


def validate(policy, graph):
    # Enforce only the canonical graph we construct; never import an arbitrary definition.
    require(wire(graph) == wire(diagram(policy)), "unexpected definition")
    return graph["definition_digest"]
