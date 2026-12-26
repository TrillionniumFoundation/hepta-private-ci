"""Recipient. The choice accepts no availability flags, latent identity or future labels."""
from typing import NamedTuple

from stream_owner import require
from ..waitoffer.offer import select


WIDTH = 630
K = 69
MODES = ("fixed", "reactive")


class Choice(NamedTuple):
    role: str
    slot: int | None
    query: int | None


def waiting(ticket, r):
    require(type(ticket) is int and 0 <= ticket < WIDTH and
            type(r) is int and r > 0 and WIDTH % r == 0, "ticket or threshold")
    return ticket < WIDTH//r


def bands(rates):
    ends = sorted({0, WIDTH} | {WIDTH//r for r in rates.values()})
    return tuple(zip(ends, ends[1:]))


def decide(mode, plan, part, prefix, rates, ticket):
    require(mode in (*MODES, "base", "paid") and len(prefix) == 3, "decision point")
    require(all(x == plan.inputs[i] and y in (0, 1) for i, (x, y) in enumerate(prefix)),
            "unexpected approved prefix")
    if mode == "base":
        return Choice("base", None, None)
    key = (part, tuple(y for _, y in prefix))
    pos, q = select("paid", plan, prefix)
    require((pos is None) == (key not in rates), "unknown prefix schedule")
    if pos is None:
        return Choice("base", None, None)
    if mode == "paid" or not waiting(ticket, rates[key]):
        return Choice("paid", pos, q)
    slot, query = select("wait", plan, prefix)
    require(slot >= pos and query is None, "invalid service choice")
    return Choice("wait", slot, query)


class Gate:
    """Only the fixture may provision the grant. The recipient never gets it before choosing."""
    def __init__(self, permitted):
        require(type(permitted) is bool, "missing fixture")
        self._permitted = permitted
        self.choice = None
        self.revealed = False

    def commit(self, choice):
        require(self.choice is None and isinstance(choice, Choice), "already selected")
        self.choice = choice

    def reveal(self, slot):
        require(self.choice is not None and self.choice.role == "wait"
                and slot == self.choice.slot and not self.revealed, "wrong disclosure")
        self.revealed = True
        return self._permitted
