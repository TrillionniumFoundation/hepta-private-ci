"""Fixed hand-coded prior, with and without approved within-inventory adaptation."""
from prefix import ACTIONS
from stream_owner import require
from ..inventory.codec import ARMS as OLD, State, Table

ARMS = (*OLD, "A", "B")
CASES = (("C", 4096, False), ("C", 8192, False), ("C", 16384, False),
         ("F", 16384, False), ("C", 16384, True))


class Weighted(Table):
    def copy(self):
        t = super().copy()
        t.base = self.base[:]
        return t


def policy(domain, arm):
    require(arm in ARMS, "unknown")
    state = State(domain, {"A": "T", "B": "E"}.get(arm, arm))
    if arm in ("A", "B"):
        m = state.m
        w = [4 if name.startswith(("get_", "find_", "list_", "search_")) else 1
             for name in ACTIONS[domain][1:]]
        z = sum(w)
        state.table = Weighted(m)
        state.table.base = [32*m*z]+[31*m*x for x in w]+[z]*m
        require(sum(state.table.base) == 64*m*z, "mass")
    return state


def one_step(d, r, retry, boundary):
    # Length pairs include a four-byte prefix in each direction.
    return ((d+r+9)*(1+int(retry)) + d+r+12 + 14 + 26*int(boundary))


def teardown(learning):
    # Both endpoints see the expired purpose and explicit withdrawal / shutdown.
    return 40*(1+int(learning))
