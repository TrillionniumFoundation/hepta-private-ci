"""Bind observable groups to HIA and value each alternative against the other fixed groups."""

from fractions import Fraction as F

from nine_data import WHITELIST
from policy_tree import AT, STATES, lookup, recover
from product import Product, energy

import lower
import service


def index(trees):
    nodes = []
    enter = [{} for _ in range(4)]
    for b, group in enumerate(trees):
        expected = {18, 19} if b < 2 else {2, 3, 6, 7, 8, 9}
        if set(group) != expected:
            raise ValueError("unsupported root group")
        for g, t in sorted(group.items()):
            t.validate()
            enter[b][g] = len(nodes)
            nodes.append((b, g, (), (), t))
    if len(nodes) != 16:
        raise ValueError("wrong roots")
    orders = []
    moves = []
    for b, g, path, seen, t in nodes:
        item = t.step
        row = {}
        if t.tails:
            item = lower.BUY + 2 * (t.step - 1) + int(t.read)
            for k, child in enumerate(t.tails):
                event = 2 + k if t.read else 1
                row[event] = len(nodes)
                nodes.append((b, g, (*path, t.step), (*seen, event), child))
        orders.append({0: item})
        moves.append(row)
    if len(nodes) > 112:
        raise ArithmeticError("too many nodes")
    return tuple(nodes), {"enter": enter, "order": orders, "advance": moves}


def charged(t, z):
    n = 0
    while t.tails:
        n += int(t.read)
        t = t.tails[int(t.read and (t.step & z) != 0)]
    return t.step, n


def prices(tab, trees):
    product = Product(tab, "flex")
    if set(trees) != set(product.labels):
        raise ValueError("unpriced class")
    ordered = tuple(trees[g] for g in product.labels)
    center = product.column(ordered)
    table = {}
    for k, g in enumerate(product.labels):
        market = product.groups[k]
        j, _ = lookup(trees[g])
        weights = product.share[k]
        base = tuple(center.q[z] - weights[z] * market.q[z][j[z]] for z in STATES)
        matrix = []
        for z in STATES:
            row = []
            s = weights[z]
            a = base[z]
            for v in market.q[z]:
                gain = (1 - 2 * a) * v - s * v * v
                if (a + s * v) * (1 - a - s * v) - a * (1 - a) != s * gain:
                    raise ArithmeticError("conditional risk increment")
                row.append(gain * market.p[z])
            matrix.append(row)
        table[g] = market, tuple(matrix)
    return table


def counterfactual(market, points, path, seen, t):
    cells = [
        z
        for z in STATES
        if all(
            e == 1 or e == 2 + int(bool(z & g)) for g, e in zip(path, seen, strict=True)
        )
    ]
    mass = sum(market.p[z] for z in cells)
    if mass <= 0:
        raise ArithmeticError("unseen history")
    now = {int(j): sum(points[z][j] for z in cells) for j in AT[path]}
    chosen = max(now, key=now.get)
    value = F(0)
    for z in cells:
        j, n = charged(t, z)
        value += points[z][j] - n * market.p[z] * market.price
    if not t.tails:
        if value != now[chosen] or value != now[t.step]:
            raise ArithmeticError("worse terminal")
        chosen = t.step
    go = float(value / mass)
    immediate = float(now[chosen] / mass)
    if bool(t.tails) != (go > immediate + 1e-12):
        raise ArithmeticError("no verified improvement")
    return chosen, immediate, go


class Bound(service.Controller):
    def __init__(self, directory, name, record, tabs):
        trees = tuple(
            {int(g): recover(t) for g, t in row["deploy_plan"].items()}
            for row in record["roots"]
        )
        self.nodes, tables = index(trees)
        values = tuple(
            prices(tab, local) for tab, local in zip(tabs, trees, strict=True)
        )
        self.levels = [
            counterfactual(*values[b][g], path, seen, t)
            for b, g, path, seen, t in self.nodes
        ]
        self.proof = lower.compile_all(directory, name, tables)
        self.program = lower.Program(directory, name, tables, self.proof)

    def cursor(self, initial, threshold):
        visible = initial.open()
        number = 9 if initial.letter < 0 else int(WHITELIST[initial.letter].sum())
        group = 2 * number + int(energy(visible.audio)[0] >= threshold)
        return Cursor(self, group)


class Cursor:
    def __init__(self, owner, group):
        self.owner = owner
        self.group = group
        self.expected = None
        self.pending = None

    def propose(self, node):
        if self.pending is not None or self.expected == -1:
            raise ValueError("request closed or pending")
        if self.expected is None:
            actual = self.owner.program.call("enter", node, self.group)
        else:
            if node != self.expected:
                raise ValueError("unexpected history")
            actual = node
        reply = self.owner.propose(actual)
        if reply[0]:
            self.pending = (node, actual)
        else:
            self.expected = -1
        return reply

    def advance(self, node, event):
        if self.pending is None or node != self.pending[0]:
            raise ValueError("unexpected receipt")
        self.expected = self.owner.advance(self.pending[1], event)
        self.pending = None
        return self.expected
