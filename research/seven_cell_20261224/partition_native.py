"""Disjoint merge of additive delayed states. Membership comes from the host."""
import ctypes as ct
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import random
import sys

from trace_native import ERROR, MAX, Q, START, add
from writers import ensure


def partition_names():
    names = []
    for p in product(range(4),repeat=4):
        if p[0] or any(p[i]>max(p[:i])+1 for i in range(1,4)):
            continue
        names.append("".join(map(str,p)))
    return tuple(sorted(names,key=lambda k:(len(set(k)),k)))


PARTS = partition_names()
CLUSTERS = {p:tuple(sum(1<<i for i,c in enumerate(p) if c==v) for v in p) for p in PARTS}


class Join:
    def __init__(self,root):
        lib = root/"trace_merge.so"
        meta = json.loads((Path(__file__).resolve().parent/"merge_build.json").read_bytes())
        ensure(sha256(lib.read_bytes()).hexdigest()==meta["modules"]["trace_merge"]["shared_sha256"],
               "union pin")
        self.fn = ct.CDLL(str(lib.resolve())).trace_merge
        self.fn.argtypes = [ct.c_uint64]*5
        self.fn.restype = ct.c_uint64
        self.calls = 0

    def merge(self,a,b,i,j):
        values = tuple(self.fn(a[k],b[k],k,i,j) for k in range(3))
        self.calls += 3
        ensure(max(values)<=MAX and all(a[k]+b[k]-START[k]==values[k] for k in range(3)),
               "merged prior")
        return values

    def active(self,v,states):
        # Exactly the eight subsets containing v. Each nontrivial state needs one merge.
        cache = {1<<v:states[v]}
        for other in range(4):
            if other==v:
                continue
            for mask,value in tuple(cache.items()):
                bit = 1<<other
                cache[mask|bit] = self.merge(value,states[other],mask,bit)
        return cache


def check(folder):
    ensure(len(PARTS)==15 and PARTS[0]=="0000" and PARTS[-1]=="0123","Bell number")
    join = Join(folder)
    valid = invalid = 0
    for i,j,k in product(range(17),range(17),range(4)):
        ok = k<3 and 0<i<16 and 0<j<16 and i&j==0
        value = START[k] if k<3 else 0
        ensure(join.fn(value,value,k,i,j)==(value if ok else ERROR),"disjoint support")
        valid += int(ok)
        invalid += int(not ok)
    for a,b,k in ((MAX,MAX,0),(0,START[0],0),(START[1],0,1),(MAX+1,0,2),(0,MAX+1,2)):
        ensure(join.fn(a,b,k,1,2)==ERROR,"invalid state")
        invalid += 1
    rnd = random.Random(612249)
    atoms = [START]*4
    direct = [START]*16
    for t in range(2048):
        v = rnd.randrange(4)
        args = rnd.randrange(Q+1),rnd.randrange(Q+1),rnd.randrange(2)
        atoms[v] = add(atoms[v],*args)
        for mask in range(1,16):
            if mask & (1<<v):
                direct[mask] = add(direct[mask],*args)
        cache = join.active(v,atoms)
        ensure(len(cache)==8 and all(direct[k]==state for k,state in cache.items()),"history")
        ensure(set(cache)=={val[v] for val in CLUSTERS.values()},"all active subsets")
    return dict(valid=valid,rejected=invalid,partitions=PARTS,native_calls=join.calls,
                history_equivalences=2048*8)


if __name__=="__main__":
    print(json.dumps(check(Path(sys.argv[1])),indent=2,sort_keys=True))
