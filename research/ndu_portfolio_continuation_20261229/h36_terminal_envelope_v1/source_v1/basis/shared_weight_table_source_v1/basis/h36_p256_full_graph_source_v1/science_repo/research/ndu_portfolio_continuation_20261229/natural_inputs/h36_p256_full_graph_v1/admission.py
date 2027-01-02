"""Freeze all original rows and gate every raw fee before dependent arithmetic."""
from dataclasses import replace
from finite_census_interval_v2 import interval_fixed as f
from four_modal_joint_v1 import four_contract as old
from h36_p256_fixed_family_v1.numerics import _profile, _fee
from h36_p256_fixed_family_v1.selection import need, integer, encode, sha
from .contract import Node, Edge, MAX_NODES, MAX_EDGES


def profile(m):
    def check():
        _profile()
        need(f.RHO.lo == f.RHO.hi == 4*f.LAMBDA.lo
             and f.LAMBDA.lo == f.LAMBDA.hi > f.SCALE//256
             and f.RATE.lo == f.RATE.hi == f.SCALE//32,
             "EXACT_AFFINE_ENVELOPE_PROFILE")
    m.step("profile", 16, check)


def gate_ticks(nodes, m):
    """Internal small-row ordinary tests use this same pre-arithmetic gate."""
    for node in nodes:
        def header():
            integer(node.index, 0, MAX_NODES-1, "NODE_ID")
            integer(node.layer, 0, 36, "NODE_LAYER")
            need(type(node.progress) is tuple and old.progress(node.progress) == node.progress
                 and sum(node.progress) == node.layer, "PROGRESS_CLOCK")
            integer(node.terminal_ticks, -4*old.SCALE, 0, "TRUE_TERMINAL_TICKS")
            integer(node.wait_ticks, 0, 4*old.SCALE, "TRUE_WAIT_TICKS")
            need(node.wait_ticks*f.SCALE <= old.SCALE*f.RATE.lo, "TRUE_WAIT_RATE")
            need(type(node.edges) is tuple and len(node.edges) <= 4
                 and (node.layer < 36 or not node.edges), "FINITE_SERVICE_AXIS")
        m.step("raw_node", 64, header)
        for edge in node.edges:
            def check():
                need(type(edge) is Edge and type(edge.action) is str
                     and edge.action in old.NEXT_COST and edge.action != "wait",
                     "REAL_SERVICE_LABEL")
                integer(edge.child, node.index+1, MAX_NODES-1, "FORWARD_CHILD")
                integer(edge.fee_ticks, 0, 4*old.SCALE, "TRUE_SERVICE_TICKS")
                need(edge.fee_ticks*f.SCALE <= old.SCALE*f.RATE.lo,
                     "TRUE_SERVICE_RATE")
            m.step("raw_edge", 16, check)


def freeze(graph, ids, originals, m):
    from four_modal_ndu_joint_v1.qualified_tail_codec import encode as graph_bytes

    def copy():
        need(len(graph["nodes"]) == MAX_NODES and len(ids) == MAX_NODES,
             "FULL_ORIGINAL_GRAPH_REQUIRED")
        nodes = tuple(Node(row["id"], row["layer"], tuple(row["progress"]),
            row["terminal"], row["wait_fee"],
            tuple(Edge(edge["label"], edge["next"], edge["fee"])
                  for edge in row["actions"])) for row in graph["nodes"])
        need(sum(len(node.edges) for node in nodes) == MAX_EDGES,
             "FULL_ORIGINAL_SERVICE_COUNT")
        return nodes
    nodes = m.step("freeze_graph", 64*MAX_NODES + 16*MAX_EDGES, copy)
    m.p["raw_nodes"] = nodes
    gate_ticks(nodes, m)
    frozen_ids = {node.progress:node.index for node in nodes}
    need(frozen_ids == ids and all(node.index == i for i, node in enumerate(nodes)),
         "SAME_COMPLETE_PROGRESS_AXIS")
    for node in nodes:
        need(all(nodes[edge.child].layer == node.layer+1 for edge in node.edges),
             "ONE_REAL_SLOT_PER_SERVICE")
    def reencode():
        frozen_graph = dict(graph, nodes=[dict(id=node.index, layer=node.layer,
            progress=list(node.progress), terminal=node.terminal_ticks,
            wait_fee=node.wait_ticks, actions=[dict(label=edge.action,
                fee=edge.fee_ticks, next=edge.child) for edge in node.edges])
            for node in nodes])
        raw = graph_bytes(frozen_graph)
        need(raw == originals["graph"], "FROZEN_NUMERIC_GRAPH_EQUALS_ORIGINAL")
        return raw
    m.step("freeze_graph", 524288, reencode)
    return nodes, frozen_ids


def convert(nodes, m):
    out = []
    m.p["prepared_nodes"] = out
    for node in nodes:
        m.group("node_conversion")
        terminal = m.call("rational", node.terminal_ticks, old.SCALE)
        wait = m.step("rational", 8, lambda: _fee(node.wait_ticks),
                      (node.wait_ticks, old.SCALE))
        edges = []
        m.p["conversion"] = dict(node=node.index, terminal=terminal,
                                 wait_fee=wait, edges=edges)
        for edge in node.edges:
            fee = m.step("rational", 8, lambda: _fee(edge.fee_ticks),
                         (edge.fee_ticks, old.SCALE))
            edges.append(replace(edge, fee=fee))
        def retain():
            need(type(terminal) is f.Interval
                 and -4*f.SCALE <= terminal.lo <= terminal.hi <= 0,
                 "WHOLE_TERMINAL_INTERVAL")
            result = replace(node, terminal=terminal, wait_fee=wait, edges=tuple(edges))
            out.append(result)
            return result
        m.step("converted_domain", 8, retain)
    return tuple(out)


def scope(view, snapshot, quality, generation, m):
    def record():
        return encode(dict(schema="hepta.h36-is-full-graph-scope.v1",
            source_generation=generation, snapshot_digest=snapshot.digest,
            run=view["run"], frontiers=view["frontiers"], bindings=view["bindings"],
            model_generation=view["model_generation"],
            resource_digest=view["resource_digest"],
            owner_input_digest=view["owner_input_digest"],
            owner_plan_digest=view["owner_plan_digest"],
            request_support_digest=view["request_support_digest"],
            quality_digest=quality.digest, profile_words=old.profile_words(),
            ticks_per_cu=old.SCALE, slot=view["slot"], progress=view["progress"],
            tail_mode=view["tail_mode"], horizon=36,
            purpose="OFFLINE_REPLAY_SUPERVISION_ONLY",
            law="frozen deterministic successful services; no failure calibration",
            historical_charges_redebited=False, execution_permission="DENY_ALL"), 65536)
    raw = m.step("scope", 2*65536, record)
    m.p["scope_raw"], m.p["scope_digest"] = raw, sha(raw)
    return raw
