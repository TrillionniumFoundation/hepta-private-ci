"""P256 affine envelopes; no tree solve, inverse, sqrt, log or cosh call."""
from finite_census_interval_v2 import interval_fixed as f
from h36_p256_fixed_family_v1.selection import need
from .contract import Tables, Action, NodeValue, MAX_NODES
from .policy import version

BOX = f.Interval(-4*f.SCALE, 0)


def tables(m):
    m.group("table_constants")
    plus = m.call("add", f.ONE, f.RHO)
    minus = m.call("sub", plus, f.LAMBDA)
    qm, qp = m.call("div", f.ONE, minus), m.call("div", f.ONE, plus)
    rows = [[], []]
    m.p["table_rows"] = rows
    for group, q in zip(rows, (qm, qp)):
        group.append((f.ONE, f.ZERO))
        for n in range(1, 37):
            m.group("table_row")
            power = m.call("mul", q, group[-1][0])
            total = m.call("mul", q, m.call("add", group[-1][1], f.ONE))

            def retain():
                need(0 <= power.lo <= power.hi <= f.SCALE
                     and 0 <= total.lo <= total.hi <= n*f.SCALE,
                     "FINITE_GEOMETRIC_TABLE")
                group.append((power, total))
                return group[-1]

            m.step("table_row", 4, retain)
    out = Tables(minus, plus, qm, qp, tuple(rows[0]), tuple(rows[1]))
    m.p["tables"] = out
    return out


def _closed(lower, upper, m):
    return m.call("intersect", m.call("interval", lower, upper), BOX)


def tail(node, slot, t, m):
    m.group("tail")
    def domain():
        need(type(slot) is int and node.layer <= slot <= 36,
             "REAL_TAIL_SLOT")
        need(type(node.terminal) is f.Interval and type(node.wait_fee) is f.Interval
             and -4*f.SCALE <= node.terminal.lo <= node.terminal.hi <= 0
             and 0 <= node.wait_fee.lo <= node.wait_fee.hi <= f.RATE.lo,
             "PREPARED_TAIL_DOMAIN")
    m.step("tail_domain", 4, domain)
    n = 36 - slot
    if n == 0:
        low = high = value = node.terminal
    else:
        pm, sm = t.minus[n]
        pp, sp = t.plus[n]
        low = m.call("sub", m.call("mul", pm, node.terminal),
                     m.call("mul", node.wait_fee, sm))
        high = m.call("sub", m.call("mul", pp, node.terminal),
                      m.call("mul", node.wait_fee, sp))
        value = _closed(low.lo, high.hi, m)
    return Action("TAIL", None, node.wait_ticks, node.wait_fee,
                  low, high, value, None, n)


def service(edge, child, t, m):
    m.group("service")
    rhs = m.call("sub", child.value, edge.fee)
    low, high = m.call("div", rhs, t.a_minus), m.call("div", rhs, t.a_plus)
    value = _closed(low.lo, high.hi, m)
    return Action(edge.action, edge.child, edge.fee_ticks, edge.fee,
                  low, high, value, child.policy_version, 0)


def sweep(nodes, scope_digest, m):
    """Internal: the public producer has frozen and admitted every original row."""
    need(type(nodes) is tuple and 0 < len(nodes) <= MAX_NODES, "FROZEN_NODE_CAP")
    p = m.p
    p.update(values=[None]*len(nodes), current_node=None, current_actions=[],
             nodes_completed=0, service_actions=0, tail_actions=0)
    try:
        t = tables(m)
        for node in reversed(nodes):
            def start():
                need(node.index < len(nodes), "NODE_INDEX")
                p["current_node"], p["current_actions"] = node.index, []
            m.step("node_begin", 4, start)
            actions = p["current_actions"]
            if node.layer < 36:
                for edge in node.edges:
                    child = p["values"][edge.child]
                    need(child is not None and edge.child > node.index,
                         "COMPLETED_SHARED_CHILD")
                    actions.append(service(edge, child, t, m))
                    p["service_actions"] += 1
                actions.append(tail(node, node.layer, t, m))
                p["tail_actions"] += 1
                chosen = m.step("node_choice", 8, lambda: max(
                    range(len(actions)), key=lambda i: actions[i].value.lo))
                value = m.call("interval", actions[chosen].value.lo,
                               max(a.value.hi for a in actions))
                need(value.lo <= value.hi, "NONEMPTY_NODE_ENCLOSURE")
            else:
                need(not node.edges, "TERMINAL_HAS_NO_SERVICE")
                chosen, value = None, node.terminal
            raw, key = version(node, tuple(actions), chosen, scope_digest, m, slot=node.layer)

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
