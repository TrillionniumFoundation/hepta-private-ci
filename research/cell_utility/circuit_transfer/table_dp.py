"""Finite search over observation-dependent query orders. Costs are integers."""
from dataclasses import dataclass
from functools import lru_cache
from itertools import product

import numpy as np

from flex_data import INF, STOP, VISITED
from teachers import require

SPLITS = (None, 100, 150, 200, 250, 300)
PENALTIES = (10, 20, 50, 1000)


@lru_cache
def geometry(radix):
    require(radix in (3, 4), "radix")
    place = radix**np.arange(6, dtype=np.int64)
    symbols = np.arange(radix**6)[:, None]//place % radix
    depth = (symbols != 0).sum(axis=1)
    return place, symbols, depth


def encode(quote, cut):
    return np.where(quote == INF, 1, 2 if cut is None else 2+(quote > cut).astype(np.int64))


def aggregate(table, cut):
    require(cut in SPLITS and table.shape == (len(table), 6) and 0 < len(table) < 65536,
            "task matrix")
    radix = 3 if cut is None else 4
    place = geometry(radix)[0]
    offsets = encode(table, cut)*place
    seen = np.where(VISITED, table[:, None, :], INF).min(axis=2)
    right = (seen == table.min(axis=1)[:, None]) & (seen < INF)
    right[:, 63] = True
    codes = offsets @ VISITED.astype(np.int64).T
    count = np.bincount(codes.ravel(), minlength=radix**6)
    hits = np.bincount(codes[right], minlength=radix**6)
    require(int(count.sum()) == len(table)*64 and count[0] == len(table), "state counts")
    return np.column_stack((count, hits))


@dataclass
class Tree:
    cut: int | None
    penalty: int
    action: np.ndarray
    net: int
    hits: int

    @property
    def radix(self):
        return 3 if self.cut is None else 4


def solve(stats, cut, penalty):
    require(cut in SPLITS and penalty in PENALTIES, "policy shape")
    radix = 3 if cut is None else 4
    place, symbols, depth = geometry(radix)
    require(stats.shape == (radix**6, 2) and stats.dtype == np.int64
            and 0 < stats[0, 0] < 65536 and np.all((stats >= 0) & (stats <= stats[0, 0])),
            "statistics")
    mass, hits = stats.T
    valid = (symbols >= 2).any(axis=1) | (depth == 6)
    require((hits <= mass).all() and (hits[~valid] == 0).all()
            and (hits[depth == 6] == mass[depth == 6]).all(), "terminal count")
    # Start with stop. While descending, replace on higher value or more correct
    # answers. Exact ties keep a legal stop, then the first legal query.
    net = np.where(valid & ((mass > 0) | (depth == 6)), hits*penalty, -(1 << 50))
    wins = hits.copy()
    action = np.full(len(mass), STOP, dtype=np.uint8)
    for level in reversed(range(6)):
        for i, weight in enumerate(place):
            ids = np.flatnonzero((depth == level) & (symbols[:, i] == 0))
            children = ids[:, None] + weight*np.arange(1, radix)
            require(np.array_equal(mass[ids], mass[children].sum(axis=1)), "branch counts")
            value = net[children].sum(axis=1) - mass[ids]
            good = wins[children].sum(axis=1)
            take = (value > net[ids]) | ((value == net[ids]) & (good > wins[ids]))
            net[ids[take]] = value[take]
            wins[ids[take]] = good[take]
            action[ids[take]] = i
    return Tree(cut, penalty, action, int(net[0]), int(wins[0]))


def execute(tree, table):
    place = geometry(tree.radix)[0]
    states = np.zeros(len(table), dtype=np.int64)
    masks = np.zeros_like(states)
    selection = np.full(len(table), INF)
    trials = np.arange(len(table))
    for _ in range(6):
        choices = tree.action[states[trials]]
        query = choices != STOP
        require((selection[trials[~query]] < INF).all(), "no answer")
        trials, k = trials[query], choices[query]
        require(not VISITED[masks[trials], k].any(), "repeated query")
        returned = table[trials, k]
        selection[trials] = np.minimum(selection[trials], returned)
        states[trials] += place[k]*encode(returned, tree.cut)
        masks[trials] |= 1 << k
    require((tree.action[states] == STOP).all(), "exhaustion")
    outcome = (selection == table.min(axis=1)) & ((selection < INF) | (masks == 63))
    counts = VISITED[masks].sum(axis=1)
    return 10*outcome-counts, outcome, counts, masks


def fold(tree):
    """Return unique postorder nodes. Stop is index 0. Query outputs are separate."""
    entries = [(STOP,)]
    intern = {entries[0]: 0}
    visits = set()
    place = geometry(tree.radix)[0]

    def visit(state):
        require(state not in visits, "state collision")
        visits.add(state)
        k = int(tree.action[state])
        if k == STOP:
            return 0
        require(state//place[k] % tree.radix == 0, "repeated decision")
        successors = [visit(state+i*int(place[k])) for i in range(1, tree.radix)]
        instruction = tuple([k]+successors)
        if instruction not in intern:
            intern[instruction] = len(entries)
            entries.append(instruction)
        return intern[instruction]

    root = visit(0)
    return entries, root, len(visits)


def validate(tree):
    nodes, root, reached = fold(tree)
    place = geometry(tree.radix)[0]
    decisions, paths = 0, 0
    depths = [0]*7
    for world in product(range(1, tree.radix), repeat=6):
        state, current, found, used = 0, root, False, 0
        for depth in range(7):
            op = int(tree.action[state])
            require(nodes[current][0] == op, "fold changed action")
            decisions += 1
            if op == STOP:
                require(found or depth == 6, "unjustified stop")
                depths[depth] += 1
                break
            require(not (used & (1 << op)), "repeated operation")
            used |= 1 << op
            found |= world[op] > 1
            state += int(place[op])*world[op]
            current = nodes[current][world[op]]
        else:
            raise ValueError("no terminal")
        paths += 1
    return dict(states=len(tree.action), reached=reached, nodes=len(nodes), paths=paths,
                transitions=decisions, depth_counts=depths)
