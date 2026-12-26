"""Charge both levels of exact source merging and the cost of retraction."""
from functools import reduce
from operator import add
from time import process_time_ns as tick

import numpy as np

from talk_codec import GRAM,CROSS,frame,inflate,same
from talk_data import need

SHAPES = (GRAM,CROSS)


def normalize(a):
    a.sum_duplicates()
    a.eliminate_zeros()
    a.sort_indices()
    return a


def merge(parts):
    need(len(parts)>0)
    return tuple(normalize(reduce(add,[p[i] for p in parts]).copy()) for i in (0,1))


def deduct(a,b):
    return tuple(normalize(x-y) for x,y in zip(a,b))


def compare(a,b):
    for x,y in zip(a,b):
        same(x,y)


def route(parts,total,expected):
    """The first source is also relay, existing summaries are retained for replacement."""
    need(len(parts)==len(expected)==16)
    record = {}
    elapsed = {}
    for count in (16,8,4,2,1):
        stamp = tick()
        size = len(parts)//count
        inner = 0
        upper = []
        groups = []
        for i in range(0,len(parts),size):
            inner += sum(expected[i+1:i+size])
            combo = merge(parts[i:i+size])
            frames = [frame(a)[1] for a in combo]
            upper.append(sum(map(len,frames)))
            group = tuple(inflate(f,s) for f,s in zip(frames,SHAPES))
            compare(combo,group)
            groups.append(group)
        compare(total,merge(groups))
        if count==16:
            need(upper==expected)
        received = tick()
        resets = []
        for i,part in enumerate(parts):
            at = i//size
            if size==1:
                resets.append(0)
                retained = groups[:at]+groups[at+1:]
                compare(merge(retained),deduct(total,part))
            else:
                old = groups[at]
                keep = [p for k,p in enumerate(parts) if k//size==at and k!=i]
                after = merge(keep)
                compare(after,deduct(old,part))
                frames = [frame(a)[1] for a in after]
                resets.append(sum(map(len,frames)))
                replacement = tuple(inflate(f,s) for f,s in zip(frames,SHAPES))
                compare(replacement,after)
                compare(merge([deduct(total,old),replacement]),deduct(total,part))
        record[str(count)] = dict(local=inner,upper=upper,wire=sum(upper)+inner,replace=resets,
                                  upper_sum=sum(upper),removal_sum=sum(resets))
        elapsed[str(count)] = [received-stamp,tick()-received]
    return record,elapsed
