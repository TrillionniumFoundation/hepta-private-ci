"""Separate synthetic test fixture. No deadlines are passed to the learned program."""
from dataclasses import replace
import numpy as np
class Hidden:
    def __init__(self):
        self._limit=np.random.default_rng(6310201).permutation(np.tile(np.arange(16),2))
    def respond(self,q):
        return (q,bool(q.age<=self._limit[q.context]))
    def score(self,c,age,sign,shift=False):
        limit=int(self._limit[c])
        if shift:limit=15-limit
        return (int(sign>0) if sign and age<=limit else 2)
