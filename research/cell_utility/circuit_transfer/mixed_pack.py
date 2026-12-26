"""Optimize ordered deliveries with a one-way model-only restriction."""
from dataclasses import dataclass
from functools import lru_cache
from itertools import product

import numpy as np

from gather import (COUNTS, D, HEADER, NLOWER, ROUTES, layout, pack,
                    parse_stats, require, stats, unpack)
from root_round import solve_root

RULES = ("models", "replicate", "bytes", "price")
UP, MODEL, COPY, CONFIRM = range(4)


@dataclass(frozen=True)
class Cost:
    wire: int = 0
    copies: int = 0
    pairs: int = 0

    def __add__(self, other):
        return Cost(self.wire+other.wire, self.copies+other.copies, self.pairs+other.pairs)

    def key(self, rule):
        rate = 1000 if rule == "price" else 0
        return self.wire+rate*self.copies, self.copies, self.pairs


class Planner:
    """A planner knows exactly one full connected component."""
    def __init__(self, bank, heads, parents, subtrees):
        self.parents, self.groups = parents, subtrees
        self.children = {i: sorted(j for j in bank if parents[j] == i) for i in bank}
        self.models, self.complements = {}, {}
        self.sources = {}
        for j in sorted(bank):
            if parents[j] is None:
                continue
            self.models[j] = pack([heads[t] for t in subtrees[j]], 4)
            missing = sorted(set(bank)-set(subtrees[j]))
            self.sources[j] = len(missing)
            self.complements[j] = pack([stats(bank[t]) for t in missing], 2)

    def edge(self, node, use):
        p = self.complements if use else self.models
        return Cost(HEADER.size+1+len(p[node]), int(use), self.sources[node] if use else 0)

    def choose(self, owner, rule):
        require(rule in RULES, "rule")
        @lru_cache(None)
        def walk(i, has_stats):
            cost, winners = Cost(), {}
            for j in self.children[i]:
                options = (False, True) if has_stats else (False,)
                if rule in ("models", "replicate"):
                    options = (has_stats and rule == "replicate",)
                entries = []
                for use in options:
                    default, _ = walk(j, use)
                    entries.append((default+self.edge(j, use), use))
                best, winners[j] = min(entries, key=lambda v: v[0].key(rule))
                cost += best
            return cost, winners
        return walk(owner, True)

    def brute(self, root, rule):
        nodes = sorted(set(self.groups[root])-{root})
        values = []
        for flags in product((False, True), repeat=len(nodes)):
            assignment = {root: True, **dict(zip(nodes, flags))}
            if any(assignment[i] and not assignment[self.parents[i]] for i in nodes):
                continue
            if rule in ("models", "replicate") and any(a != (rule == "replicate") for a in flags):
                continue
            values.append(sum((self.edge(i, assignment[i]) for i in nodes), Cost()))
        return min(values, key=lambda v: v.key(rule))


def participate(owner, data, x, links, job):
    version, order, code, mu, offset, route, rule = job
    parents, groups = layout(order, code, offset, route)
    parent = parents[owner]
    children = [i for i in order if parents[i] == owner]
    subtree = groups[owner]
    root = owner
    while parents[root] is not None:
        root = parents[root]
    component = groups[root]
    c = data[1].shape[1]
    tx, rx = [0]*4, [0]*4
    profile = ROUTES.index(route)*len(RULES)+RULES.index(rule)

    def tag(a, b, kind):
        return HEADER.pack(b"HM01", version, code, a, b, kind, profile, c, mu)
    def send(dst, kind, payload):
        raw = tag(owner, dst, kind)+payload
        links[dst].send_bytes(raw)
        tx[kind] += len(raw)
    def receive(src, options):
        require(links[src].poll(30), "missing update")
        wire = links[src].recv_bytes(maxlength=HEADER.size+2+8*(NLOWER+D*c))
        kind, = [k for k in options if wire[:HEADER.size] == tag(src, owner, k)]
        rx[kind] += len(wire)
        return kind, wire[HEADER.size:]
    def consume(payload, sources):
        batch = unpack(payload, len(sources)*(NLOWER+D*c), 2)
        return {n: parse_stats(row, c) for n, row in zip(sources, np.split(batch, len(sources)), strict=True)}

    bank = {owner: data}
    for j in children:
        bank.update(consume(receive(j, (UP,))[1], groups[j]))
    require(sorted(bank) == subtree, "upstream coverage")
    trusted, copies, exposed = True, 0, 0
    if parent is not None:
        send(parent, UP, pack([stats(bank[t]) for t in subtree], 2))
        kind, payload = receive(parent, (MODEL, COPY))
        require(payload[0] in (0, 1), "root certification")
        trusted = bool(payload[0])
        if kind == COPY:
            missing = sorted(set(component)-set(subtree))
            bank.update(consume(payload[1:], missing))
            copies, exposed = 1, len(missing)
        else:
            models = unpack(payload[1:], len(subtree)*D*c, 4).reshape(len(subtree), D, c)
            heads = dict(zip(subtree, models, strict=True))
    if parent is None or copies:
        require(sorted(bank) == component, "component coverage")
        heads, cert = solve_root(bank, code, mu)
        require(cert["missing"] == 0 and trusted, "rounding decision")
        planner = Planner(bank, heads, parents, groups)
        claim, chosen = planner.choose(owner, rule)
    else:
        claim, chosen = None, {j: False for j in children}
    for j, use in chosen.items():
        if use:
            body = planner.complements[j]
        elif claim:
            body = planner.models[j]
        else:
            body = pack([heads[n] for n in groups[j]], 4)
        send(j, COPY if use else MODEL, bytes((trusted,))+body)
    pred = (x@heads[owner]).argmax(1)
    n, admitted = len(x), len(x)*int(trusted)
    for j in children:
        a, b = COUNTS.unpack(receive(j, (CONFIRM,))[1])
        require(a == b, "insufficient evidence")
        n += a
        admitted += b
    if parent is not None:
        send(parent, CONFIRM, COUNTS.pack(n, admitted))
    return dict(tx=tx, rx=rx, q=heads[owner], pred=pred, copied=copies, exposed=exposed,
                counts=(n, admitted) if parent is None else None,
                plan=claim if parent is None else None)
