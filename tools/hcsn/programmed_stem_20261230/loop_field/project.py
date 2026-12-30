"""Optional static addressing banks. Entries come only from the fixed full matrices."""
from copy import copy
import numpy as np
from .weights import COUNT, LIMIT
from .network import pack, tags

CAPACITIES = (16,32,64,128,256,512,1024)


def bucket(length):
    if type(length) is not int or not 0 <= length <= LIMIT:
        raise ValueError('invalid input length')
    return next(c for c in CAPACITIES if c >= length)


class Projection:
    """Remove rows/columns of unreachable addresses, with the same scalar coefficients."""
    def __init__(self, block, capacity):
        if capacity not in CAPACITIES or block.index['score'].stop != COUNT:
            raise ValueError('expected full matrix and supported capacity')
        self.capacity = capacity
        self._block = small = copy(block)
        ids = []
        small.index = {}
        for name, group in block.index.items():
            size = group.stop - group.start
            if size == COUNT:
                size = capacity+1
            elif size != 1:
                raise ValueError('unknown group type')
            small.index[name] = slice(len(ids),len(ids)+size)
            ids.extend(range(group.start,group.start+size))
        ids = np.asarray(ids,dtype=np.int64)
        small.state = small.index['one'].start
        small.abi = small.state + 1 + small.dynamic
        small.width = len(ids)
        small.matrices = []
        for m in block.matrices:
            end = m.shape[1]+m.shape[0]
            cols = ids[ids<m.shape[1]]
            rows = ids[(ids>=m.shape[1]) & (ids<end)] - m.shape[1]
            small.matrices.append(m[rows][:,cols].tocsr())
        self.state_ids = ids[:small.state]

    def run(self,lengths,tape):
        if np.any(lengths > self.capacity) or np.any(lengths < 0):
            raise ValueError('address not available in this bank')
        return self._block.run(lengths,tape)

    def decode(self,n,hits):
        output,_,_ = self.run(*pack([(n,hits)]))
        return [hits[i] for i in tags(output)[0]]
