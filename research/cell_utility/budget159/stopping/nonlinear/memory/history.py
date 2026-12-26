"""One-step local memory from the actual sequence of scored positions."""
import numpy as np


def expand(batch, mode):
    x = batch.x
    if mode not in ("none","previous","clock","both") or x.shape[1] != 65:
        raise ValueError("expected 65 columns")
    pieces = [x]
    if mode in ("both","previous"):
        extra = np.zeros_like(x)
        for sl in batch.blocks():
            extra[sl.start+1:sl.stop] = x[sl.start:sl.stop-1]
        pieces.append(extra)
    if mode in ("both","clock"):
        slots = np.zeros((len(x),33), dtype=np.uint8)
        for sl in batch.blocks():
            pos = np.arange(sl.stop-sl.start)
            slots[pos+sl.start, np.minimum(pos,32)] = 1
        pieces.append(slots)
    return np.column_stack(pieces)


class Stream:
    def __init__(self):
        self.reset()

    def reset(self):
        self.last = np.zeros(65, dtype=np.uint8)
        self.index = 0

    def before(self, x):
        if x.shape != (65,) or x.dtype != np.uint8 or x.max()>1 or x[-1]!=1:
            raise ValueError("state input")
        flags = np.zeros(33, dtype=np.uint8)
        flags[self.index] = 1
        result = np.concatenate([x, self.last, flags])
        self.index = min(32, self.index+1)
        self.last = x.copy()
        return result
