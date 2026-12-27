"""Bounded scalar DAG reverse with shared-input accumulation, no vector model.

Nodes are topologically ordered. Each actual node is reversed once after all
consumer cotangents have arrived. A repeated child ID is an actual repeated
edge, and its bars add. Context CE is an ordinary explicit CE node.
"""
from fractions import Fraction as F
from rational_intervals import box, add, sub, neg, mul, total
from rational_intervals import rational
import strict_pullback as primitive

MAX_NODES = 128
MAX_INPUTS = 1024


def _name(name):
    if type(name) is not str or not name or len(name) > 160:
        raise ValueError("Bounded explicit graph/input name")
    return name


def _take(inputs, name):
    return inputs[_name(name)]


def _add_to(target, name, value):
    name = _name(name)
    target[name] = add(target.get(name, F()), value)


def forward(nodes, inputs, *, root, retain):
    if (type(nodes) is not tuple or not 1 <= len(nodes) <= MAX_NODES
            or type(inputs) is not dict or len(inputs) > MAX_INPUTS):
        raise ValueError("Finite graph budget")
    inputs = {_name(k): v for k, v in inputs.items()}
    values, tapes, order = {}, {}, []
    for node in nodes:
        if type(node) is not dict:
            raise TypeError("Explicit node dictionary")
        name = _name(node["id"]); op = node["op"]
        if name in values:
            raise ValueError("Duplicate graph node")
        children = node.get("children", ())
        if type(children) is not tuple or any(c not in values for c in children):
            raise ValueError("Topological DAG; no absent/cyclic child")
        retain("graph." + name + ".request", {"node": node, "child_values": tuple(values[c] for c in children)})
        if op == "leaf":
            if set(node) != {"id", "op", "input"}:
                raise ValueError("Leaf ABI")
            value = box(_take(inputs, node["input"])); tape = None
        elif op == "subtract_fee":
            if set(node) != {"id", "op", "children", "fee"} or len(children) != 1:
                raise ValueError("Post-operator fee ABI")
            value = sub(values[children[0]], _take(inputs, node["fee"])); tape = None
        elif op == "C0":
            if set(node) != {"id", "op", "children", "weights", "increments", "coefficients", "box"} or len(children) != 2:
                raise ValueError("C0 node ABI")
            tape = primitive.c0_forward(
                tuple(_take(inputs, n) for n in node["weights"]),
                tuple(_take(inputs, n) for n in node["increments"]),
                tuple(values[c] for c in children),
                tuple(_take(inputs, n) for n in node["coefficients"]),
                node["box"], retain=lambda label, v: retain(name + "." + label, v))
            value = tape["root"]
        elif op in ("raw_CE", "normalized_CE", "controlled_CE"):
            required = {"id", "op", "children", "fee"}
            required |= {"logits", "temperature"} if op == "controlled_CE" else {"logs"}
            if set(node) != required or not 1 <= len(children) <= 5:
                raise ValueError("CE node ABI")
            control = None
            if op == "controlled_CE":
                if rational(node["temperature"]) <= 0:
                    raise ValueError("Positive fixed control inverse temperature")
                logits = node["logits"]
                if type(logits) is not tuple or len(logits) != len(children):
                    raise ValueError("Supported control logits")
                scaled = tuple(None if n is None else mul(node["temperature"], _take(inputs, n)) for n in logits)
                control = primitive._probabilities(scaled, lambda l, v: retain(name + "." + l, v), "control")
                logs = tuple(None if v is None else sub(v, control["log_total"]) for v in scaled)
            else:
                if type(node["logs"]) is not tuple or len(node["logs"]) != len(children):
                    raise ValueError("Explicit action/context raw log coordinates")
                logs = tuple(None if n is None else _take(inputs, n) for n in node["logs"])
            ce = primitive.ce_forward(tuple(values[c] for c in children), logs,
                normalized=op == "normalized_CE", fee=_take(inputs, node["fee"]),
                retain=lambda l, v: retain(name + "." + l, v))
            tape = {"ce": ce, "control": control}; value = ce["value"]
        else:
            raise ValueError("No implicit hard-max, codec, resource gate or encoder node")
        returned = {"node": node, "value": value, "tape": tape}
        retain("graph." + name + ".return", returned)
        values[name] = value; tapes[name] = returned; order.append(name)
    if root not in values or order[-1] != root:
        raise ValueError("Explicit final root")
    result = {"schema": "ndu.full-pullback.scalar-DAG.v1", "root": root,
        "order": tuple(order), "nodes": tapes, "inputs": inputs, "value": values[root],
        "all_values": values, "actual_vector_or_model_run": False}
    retain("graph.complete_forward_return", result)
    return result


def pullback(graph, seed=F(1), *, retain):
    if graph.get("schema") != "ndu.full-pullback.scalar-DAG.v1":
        raise ValueError("Fresh declared scalar graph")
    bars = {graph["root"]: box(seed)}; inputs = {}; returns = {}
    for name in reversed(graph["order"]):
        record = graph["nodes"][name]; node = record["node"]; op = node["op"]
        bar = bars.get(name, box(F()))
        children = node.get("children", ())
        if op == "leaf":
            _add_to(inputs, node["input"], bar); local = {"input": bar}
        elif op == "subtract_fee":
            _add_to(bars, children[0], bar); _add_to(inputs, node["fee"], neg(bar))
            local = {"child": bar, "fee": neg(bar)}
        elif op == "C0":
            local = primitive.c0_pullback(record["tape"], bar,
                retain=lambda l, v: retain(name + "." + l, v))
            for child, value in zip(children, local["children"]):
                _add_to(bars, child, value)
            for names, key in ((node["weights"], "raw_weights"),
                               (node["increments"], "increments"),
                               (node["coefficients"], "coefficients")):
                for input_name, value in zip(names, local[key]):
                    _add_to(inputs, input_name, value)
        else:
            local = primitive.ce_pullback(record["tape"]["ce"], bar,
                retain=lambda l, v: retain(name + "." + l, v))
            for child, value in zip(children, local["values"]):
                _add_to(bars, child, value)
            _add_to(inputs, node["fee"], local["outside_fee"])
            if op == "controlled_CE":
                control_bars = primitive.logsoftmax_pullback(local["logs"], record["tape"]["control"],
                    node["temperature"], retain=lambda l, v: retain(name + "." + l, v))
                for input_name, value in zip(node["logits"], control_bars):
                    if input_name is not None:
                        _add_to(inputs, input_name, value)
                local = dict(local, control_logits=control_bars)
            else:
                for input_name, value in zip(node["logs"], local["logs"]):
                    if input_name is not None:
                        _add_to(inputs, input_name, value)
        retain("graph." + name + ".complete_reverse_return", local)
        returns[name] = local
    result = {"schema": "ndu.full-pullback.scalar-DAG-bars.v1",
        "root_seed": box(seed), "node_bars": bars, "input_bars": inputs,
        "local_returns": returns, "one_reverse_per_actual_node": len(returns),
        "fees_accumulated_at_their_original_positions": True,
        "encoder_or_generator_gradient_supplied": False}
    retain("graph.complete_pullback_return", result)
    return result
