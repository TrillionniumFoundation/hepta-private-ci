"""Materialize only records touched by a sequential local codec run."""
from collections import OrderedDict
import json
from ..direct_compose_patch.codec import Index
from ..direct_compose_state.simulator import canonical


class Table:
    def __init__(self,cache,name,rows):
        self.cache = cache
        self.name = name
        self.rows = rows

    def __contains__(self,key):
        return key in self.rows

    def __getitem__(self,key):
        return self.cache.resolve((self.name,key),self.rows[key])


class Lazy(Index):
    def __init__(self,model,limit=None):
        self.tables = sorted(vars(model))
        self.keys = {k:sorted(t) for k,t in vars(model).items()}
        self.ordinals = {k:{x:i for i,x in enumerate(t)} for k,t in self.keys.items()}
        self.rows = {k:Table(self,k,t) for k,t in vars(model).items()}
        self.limit = limit
        self.cache = OrderedDict()
        self.hits = self.misses = self.peak = 0

    def resolve(self,index,model):
        if index in self.cache:
            self.cache.move_to_end(index)
            self.hits += 1
            return self.cache[index]
        self.misses += 1
        value = json.loads(canonical(model))
        if self.limit!=0:
            if self.limit is not None and len(self.cache)>=self.limit:
                self.cache.popitem(last=False)
            self.cache[index] = value
            self.peak = max(self.peak,len(self.cache))
        return value


def occupancy(index):
    if isinstance(index,Lazy):
        items = tuple(index.cache.values())
        hits,misses,peak = index.hits,index.misses,index.peak
    else:
        items = tuple(v for rows in index.rows.values() for v in rows.values())
        hits,misses,peak = 0,0,len(items)
    return dict(records=len(items),peak=peak,hits=hits,misses=misses,
                retained_bytes=sum(len(json.dumps(v,sort_keys=True,default=str).encode()) for v in items))
