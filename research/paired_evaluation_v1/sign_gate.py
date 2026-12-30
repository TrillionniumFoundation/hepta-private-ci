"""Exact alpha and cutoff from evolution/sign_gate.py. Legacy scoring CLI intentionally omitted."""
from fractions import Fraction as Q
from math import comb


def need(ok, msg):
    if not ok: raise ValueError(msg)


def alpha(generation, candidates):
    need(type(generation) is int and generation > 0 and
         type(candidates) is int and candidates > 0, 'generation or number of arms')
    return Q(1, 20*generation*(generation+1)*candidates)


def cutoff(n, g, k):
    """Smallest win count meeting the assigned upper-tail budget, or None."""
    need(type(n) is int and 1 <= n <= 4096, 'cluster count')
    limit=alpha(g,k)
    accumulated=0
    for w in range(n,-1,-1):
        accumulated += comb(n,w)
        if accumulated*limit.denominator > (1 << n)*limit.numerator:
            return None if w==n else w+1
