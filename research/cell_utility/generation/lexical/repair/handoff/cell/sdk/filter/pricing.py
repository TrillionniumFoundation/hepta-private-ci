"""Exact accounting in bytes and separately specified hypothetical prices."""
from fractions import Fraction

METHODS = ("two", "first", "cold", "warm", "hold", "select")


def budget(name, n, s):
    if not (0 <= s <= n):
        raise ValueError("invalid panel counts")
    wire, starts, peer = {
        "two": (88*n, n, n),
        "first": (159*n-9*s, 2*n, n-s),
        "cold": (85*n+65*s, n+s, n-s),
        "warm": (85*n-2*s, n, n-s),
        "hold": (159*n-76*s, 2*n-s, n-s),
        "select": (85*n, n, n),
    }[name]
    return dict(wire=wire, starts=starts, peer=peer)


def cost(name, n, s, k=0, j=0):
    row = budget(name, n, s)
    return row["wire"]+row["starts"]*k+row["peer"]*j


def prices(n, s):
    return dict(tasks=n, local=s, cold_minus_two=65*s-3*n,
                cold_wins_when_k_minus_j_below=(str(Fraction(3*n, s)-65) if s else None),
                warm_minus_two=-3*n-2*s,
                warm_minus_select=-2*s,
                cold_minus_first=-74*(n-s), warm_minus_hold=-74*(n-s),
                warm_minus_cold=-67*s)
