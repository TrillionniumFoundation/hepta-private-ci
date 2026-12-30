"""Map candidate edges to a tape. This module has no host decoder or pointer walk."""
from dataclasses import dataclass
import numpy as np
from .block import Block
from .weights import LIMIT, HIT_MAX


@dataclass(frozen=True,order=True)
class Interval:
    left: int
    right: int
    weight: int


def tape(length, hits):
    if type(length) is not int or not 0 <= length <= LIMIT or len(hits) > HIT_MAX:
        raise ValueError('input capacity')
    end_at = [[] for _ in range(length+1)]
    for tag, h in enumerate(hits, 1):
        if not (all(type(q) is int for q in (h.left,h.right,h.weight))
                and 0 <= h.left < h.right <= length and 10 <= h.weight <= 16):
            raise ValueError('input edge')
        end_at[h.right].append((h.left,h.right,h.weight,1,tag,0))
    data = np.zeros((2*length+len(hits),6), dtype=np.int64)
    offset = 0
    for j, edges in enumerate(end_at[1:],1):
        data[offset] = (j-1,j,0,0,0,0)
        offset += 1
        if edges:
            data[offset:offset+len(edges)] = edges
            offset += len(edges)
    data[offset:,5] = 1
    return data


def pack(rows):
    tapes = [tape(n,h) for n,h in rows]
    lengths = np.asarray([n for n,_ in rows],dtype=np.int64)
    width = max(map(len,tapes))
    x = np.zeros((width,6,len(rows)),dtype=np.int64)
    x[:,5] = 1    # Pad with reverse steps. Cursor zero is absorbing.
    for i, events in enumerate(tapes):
        x[:len(events),:,i] = events
    return lengths,x


def tags(pulses):
    # Reverse a fixed output axis, remove blank symbols and convert to zero-based IDs.
    return [tuple(int(i)-1 for i in column if i) for column in pulses[::-1].T]


class Network:
    def __init__(self, variant='loop'):
        self.block = Block(variant)

    def ids(self, length, hits):
        return tags(self.block.run(*pack([(length,hits)]))[0])[0]

    def decode(self, length, hits):
        return [hits[i] for i in self.ids(length,hits)]
