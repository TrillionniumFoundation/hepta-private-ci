"""Finite public-history input model. No candidate execution at source stage."""
from dataclasses import dataclass
from fractions import Fraction as F
from types import MappingProxyType


@dataclass(frozen=True)
class Outcome:
    probability: F
    receipt: str
    charge: tuple
    duration: int
    flow: F
    child: str


@dataclass(frozen=True)
class Action:
    name: str
    stop: bool
    outcomes: tuple


@dataclass(frozen=True)
class Node:
    key: str
    history: tuple
    remaining: int
    budget: tuple
    mask: int
    committed: bool
    public_view: tuple
    payoff: object
    actions: tuple


class Profile:
    """Full public tree; equal receipts cannot expose distinct hidden children.

    Syntactic overspend/overrun successors may be negative; execution rejects them.
    Every flow is the frozen local discounted net reward, including its stated fees.
    """
    def __init__(self, name, root, nodes, beta=F(1)):
        self.name, self.root, self.beta = name, root, beta
        rows = tuple(nodes)
        assert rows and len(rows) <= 4096 and type(beta) is F and 0 < beta <= 1
        assert len({n.key for n in rows}) == len(rows)
        self.nodes = MappingProxyType({n.key: n for n in rows})
        assert root in self.nodes and self.nodes[root].history == ()
        dimensions = len(self.nodes[root].budget)
        assert 1 <= dimensions <= 4
        assert len({n.history for n in rows}) == len(rows), 'one node per information history'
        for n in rows:
            assert isinstance(n.key, str) and n.key
            assert type(n.remaining) is int and -3 <= n.remaining <= 3
            assert type(n.mask) is int and 0 <= n.mask <= 3 and type(n.committed) is bool
            assert isinstance(n.history, tuple) and isinstance(n.public_view, tuple)
            assert all(type(pair) is tuple and len(pair) == 2 and all(type(s) is str for s in pair)
                       for pair in n.history)
            assert type(n.actions) is tuple and type(n.budget) is tuple
            assert len(n.budget) == dimensions and all(type(x) is F for x in n.budget)
            assert (type(n.payoff) is F) if n.committed else n.payoff is None
            assert not n.committed or (n.mask == 3 and not n.actions)
            assert len(n.actions) <= 8 and len({a.name for a in n.actions}) == len(n.actions)
            for a in n.actions:
                assert type(a) is Action and type(a.outcomes) is tuple
                assert isinstance(a.name, str) and a.name and type(a.stop) is bool
                assert 1 <= len(a.outcomes) <= 8
                assert all(type(o.probability) is F and o.probability >= 0 for o in a.outcomes)
                assert sum((o.probability for o in a.outcomes), F(0)) == 1
                receipt_children = {}
                for o in a.outcomes:
                    assert type(o) is Outcome and type(o.charge) is tuple
                    assert isinstance(o.receipt, str) and o.receipt and o.child in self.nodes
                    assert type(o.duration) is int and 0 <= o.duration <= 3
                    assert a.stop or o.duration >= 1
                    assert type(o.flow) is F and len(o.charge) == dimensions
                    assert all(type(x) is F and x >= 0 for x in o.charge)
                    child = self.nodes[o.child]
                    assert child.history == n.history+((a.name, o.receipt),)
                    assert child.remaining == n.remaining-o.duration
                    assert child.budget == tuple(b-c for b, c in zip(n.budget, o.charge))
                    assert child.committed == a.stop
                    assert receipt_children.setdefault(o.receipt, o.child) == o.child
        reached, pending = set(), [root]
        while pending:
            key = pending.pop()
            if key not in reached:
                reached.add(key)
                pending.extend(o.child for a in self.nodes[key].actions for o in a.outcomes)
        assert reached == set(self.nodes), 'closed syntactic tree including zero-probability outcomes'
