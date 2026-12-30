"""Follow-up seeds and two adversarial placements; original tests remain frozen."""
from pathlib import Path
import sys,hashlib,json,random
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
import track_cases as old
SPECS={'honest':(123203,64),'random_early':(223007,96),'mixed':(311441,96),
    'late':(442037,64),'original_hard':(555323,32),'interleaved_hard':(665423,32)}


def sequence(kind):
    seed,n=SPECS[kind]
    rng=random.Random(seed)
    errors=random.Random(seed+80143)
    a,b=old.A0,old.B0
    def rel():
        if kind.endswith('_hard'):return old.change(rng,'worst')
        return old.change(rng,'mixed' if kind=='mixed' else 'double')
    def noise():
        if kind=='honest':return ()
        if kind=='original_hard':return (16,32)
        if kind=='interleaved_hard':return (31,32)
        indices=list(range(25 if kind=='late' else 1,33))
        return tuple(sorted(errors.sample(indices,errors.randrange(3) if kind=='mixed' else 2)))
    for _ in range(n):
        a=tuple(a[i] for i in rel())
        b=tuple(b[i] for i in rel())
        yield a,b,noise(),noise()


def manifest():
    return {k:dict(n=n,seed=seed,digest=hashlib.sha256(json.dumps(list(sequence(k)),
        separators=(',',':')).encode()).hexdigest()) for k,(seed,n) in SPECS.items()}
