"""Validate and prepare a complete candidate before publishing in this serial replay."""
from dataclasses import dataclass
from time import perf_counter_ns

import numpy as np

from ... import low


@dataclass
class Receiver:
    ledger: object
    state: object
    gram: np.ndarray
    rhs: np.ndarray

    def __post_init__(self):
        d, k = self.ledger.width, self.ledger.classes
        if (self.gram.shape != (d, d) or self.rhs.shape != (d, k)
                or self.gram.dtype != np.float64 or self.rhs.dtype != np.float64
                or not self.gram.flags.writeable or not self.rhs.flags.writeable
                or np.shares_memory(self.gram, self.rhs)):
            raise ValueError("invalid receiver buffers")

    def accept(self, packet, fn):
        tick = perf_counter_ns()
        src = self.ledger.parse(packet)
        d, k = self.ledger.width, self.ledger.classes
        u, v = src.dense32(d, k)
        if (self.state.r is None or self.state.r.shape != (d, d)
                or self.state.w.shape != (d, k) or u.shape != (1, d) or v.shape != (1, k)):
            raise ValueError("incompatible native buffer dimensions")
        before_edit = perf_counter_ns()
        # The work vector fills beyond the input support. Never shorten the native row.
        head = low.remove(fn, self.state, u, v)
        before_cache = perf_counter_ns()
        values, ids = src.values, src.ids
        if ids is None:
            sub = self.gram
            column = self.rhs[:, src.label]
        else:
            pos = np.ix_(ids, ids)
            sub = self.gram[pos]
            column = self.rhs[ids, src.label]
        new_gram = sub-np.multiply.outer(values, values)
        new_column = column-values
        if (not np.isfinite(new_gram).all() or (np.diag(new_gram) <= 0.).any()
                or not np.isfinite(new_column).all()):
            raise ArithmeticError("invalid moment update")
        if ids is None:
            self.gram = new_gram
            self.rhs[:, src.label] = new_column
        else:
            self.gram[pos] = new_gram
            self.rhs[ids, src.label] = new_column
        self.state = head
        self.ledger.seen[src.row] = True
        self.ledger.next += 1
        return ((before_edit-tick)/1e6, (before_cache-before_edit)/1e6,
                (perf_counter_ns()-before_cache)/1e6)
