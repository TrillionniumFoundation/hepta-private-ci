"""One whole DAG pass with the same affine bounds and complete child policies."""
from dataclasses import replace
from finite_census_interval_v2 import interval_fixed as f
from h36_p256_fixed_family_v1.selection import need
from h36_p256_full_graph_v1 import numeric as affine, policy
from h36_p256_full_graph_v1.contract import NodeValue, MAX_NODES
from .query import enclose


def query_row(node, slot, m, *, purpose="graph"):
    def start():
        need(len(m.p["query_indices"]) <= MAX_NODES
             and purpose in ("graph", "current_tail"), "FINITE_QUERY_INDEX_ROWS")
        row = dict(kind=0 if purpose == "graph" else 1,
                   node=node.index, slot=slot, first=len(m.p["query_values"]),
                   services=0, waits=0, stop=None, complete=False)
        m.p["query_indices"].append(row)
        return row
    return m.step("query_index", 32, start)


def close_row(row, m):
    row["stop"] = len(m.p["query_values"])
    need(row["stop"]-row["first"] == row["services"]+row["waits"],
         "COMPLETE_QUERY_INDEX_RANGE")
    row["complete"] = True


def service(edge, child, t, grid, m):
    pending = dict(edge=edge, child=child, affine=None, rhs=None, table=None, value=None)
    m.p["edge_pending"] = pending
    old = affine.service(edge, child, t, m)
    pending["affine"] = old
    rhs = m.call("sub", child.value, edge.fee)
    pending["rhs"] = rhs
    table = enclose(rhs, grid, m)
    pending["table"] = table
    value = m.call("intersect", old.value, table)
    out = replace(old, value=value)
    pending["value"] = out
    return out


def tail(node, slot, t, grid, m):
    pending = dict(node=node, slot=slot, affine=None, current_slot=None,
                   rhs=None, current_value=node.terminal, waits_completed=0, value=None)
    m.p["tail_pending"] = pending
    old = affine.tail(node, slot, t, m)
    pending["affine"] = old
    value = node.terminal
    for actual_slot in range(35, slot-1, -1):
        m.group("wait_rhs")
        pending["current_slot"] = actual_slot
        rhs = m.call("sub", value, node.wait_fee)
        pending["rhs"] = rhs
        value = enclose(rhs, grid, m)
        pending["current_value"] = value
        pending["waits_completed"] += 1
    if slot == 36:
        pending["value"] = old
        return old
    value = m.call("intersect", old.value, value)
    out = replace(old, value=value)
    pending["value"] = out
    return out


def sweep(nodes, scope_digest, grid, m):
    """Internal; the producer has frozen and admitted every original row."""
    need(type(nodes) is tuple and 0 < len(nodes) <= MAX_NODES, "FROZEN_NODE_CAP")
    p = m.p
    p.update(values=[None]*len(nodes), current_node=None, current_actions=[],
             nodes_completed=0, service_actions=0, tail_actions=0)
    try:
        t = affine.tables(m)
        for node in reversed(nodes):
            def start():
                need(node.index < len(nodes), "NODE_INDEX")
                p["current_node"], p["current_actions"] = node.index, []
            m.step("node_begin", 4, start)
            row = query_row(node, node.layer, m)
            actions = p["current_actions"]
            if node.layer < 36:
                for edge in node.edges:
                    child = p["values"][edge.child]
                    need(child is not None and edge.child > node.index,
                         "COMPLETED_SHARED_CHILD")
                    actions.append(service(edge, child, t, grid, m))
                    row["services"] += 1
                    p["service_actions"] += 1
                actions.append(tail(node, node.layer, t, grid, m))
                row["waits"] = 36-node.layer
                p["tail_actions"] += 1
                chosen = m.step("node_choice", 8, lambda: max(
                    range(len(actions)), key=lambda i: actions[i].value.lo))
                value = m.call("interval", actions[chosen].value.lo,
                               max(a.value.hi for a in actions))
                need(value.lo <= value.hi, "NONEMPTY_NODE_ENCLOSURE")
            else:
                need(not node.edges, "TERMINAL_HAS_NO_SERVICE")
                chosen, value = None, node.terminal
            close_row(row, m)
            raw, key = policy.version(node, tuple(actions), chosen, scope_digest,
                                      m, slot=node.layer)
            def commit():
                out = NodeValue(node.index, value, tuple(actions), chosen, raw, key)
                p["values"][node.index] = out
                p["nodes_completed"] += 1
                return out
            m.step("node_commit", 8, commit)
        def finish():
            result = tuple(p["values"])
            p["numeric_provisional"] = result
            return result
        result = m.step("numeric_finish", 2*len(nodes)+16, finish)
        p["numeric_returned"] = True
        return result
    except BaseException as error:
        m.failed(error)
        raise
