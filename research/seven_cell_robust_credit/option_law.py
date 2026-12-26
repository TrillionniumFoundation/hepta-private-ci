"""Exact probability numerators for binary streams with observed or hidden state."""
from itertools import product
import math


def count(y,p):
    n = sum(y)
    return p**n*(8-p)**(len(y)-n)


def chain(y,i,j):
    return math.prod((i,j)[x] if z else 16-(i,j)[x] for x,z in zip(y,y[1:]))


def draws(mode,i,j,mix,up,down):
    for y in product((0,1),repeat=8):
        if mode=="observed":
            w = chain(y,i,j)
        elif mode=="latent":
            w = (8-mix)*count(y,i)+mix*count(y,j)
        else:
            raise ValueError("model")
        yield y[:7],up if y[7] else -down,w
