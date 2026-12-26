"""Compare full and compact predictors across actual tasks, forks and restarts."""
from collections import Counter
from hashlib import sha256
import itertools
import json
from pathlib import Path
import random
import sys

from branch_model import Branch, Tree, ensure, Q
from branch_recheck import data
from branch_study import unpack
from leaf_store import (CAP, DEPTH, EMPTY, HEADER, LIMIT, ROW, VERSION, Store, decode, encode,
                        expand, predict, ref, restore)
import gzip


def pin(raw):
    return sha256(raw).digest()


def tests(k):
    for i in range(LIMIT):
        ensure(encode(decode(i))==i,"alias")
    vmax = (1<<64)-1
    valid = invalid = 0
    for args in itertools.product((0,1,1<<32,(1<<32)+1,CAP,CAP-1,(CAP-1)*(CAP+2),vmax),
                                  (0,1,LIMIT-1,LIMIT,vmax),(0,1,LIMIT-1,LIMIT,vmax),
                                  (0,1,CAP-1,CAP,CAP+1,vmax),(0,1,CAP-1,CAP,CAP+1,vmax)):
        u = k.fn(*args)
        ensure(u==ref(*args),"HIA packed word")
        valid += int(u!=0)
        invalid += int(u==0)
    a,b = decode(0),decode(1)
    update = [(a,2,1),(b,1,0)]
    new = k.apply(EMPTY,pin(EMPTY),0,update)
    old = HEADER.pack(VERSION,1,1,CAP)+ROW.pack(1,CAP)
    bad = [
        (EMPTY,b"",0,update),(new,pin(new),0,update),(EMPTY,pin(EMPTY),1,update),
        (old,pin(old),1,update),(new,pin(new),1,[]),(new,pin(new),1,update+update),
        (new,pin(new),1,[(a,False,False)]),(new,pin(new),1,[(a,1,2)]),
        (new,pin(new),1,[(a[:-1],1,1)]),(new,pin(new),1,[(a[:-1]+(2,),1,1)])]
    mock = [new[:-1],new+b"*",b"BAD1"+new[4:],new[:12]+bytes(4)+new[16:],
            new[:16]+ROW.pack(1,1)+ROW.pack(0,2),new[:16]+ROW.pack(0,1)+ROW.pack(0,2),
            new[:16]+ROW.pack(0,0)+ROW.pack(2,3),new[:16]+ROW.pack(0,1)+ROW.pack(LIMIT,2),
            new[:16]+ROW.pack(0,(2<<32)+1)+ROW.pack(2,2)]
    bad.extend((raw,pin(raw),1,update) for raw in mock)
    for item in bad:
        try:
            k.apply(*item)
        except ValueError:
            pass
        else:
            raise AssertionError("malformed state was accepted")
    return dict(encoded_paths=LIMIT,word_valid=valid,word_rejected=invalid,
                rejected_snapshots_or_batches=len(bad))


def compare(rows,lib,leaf):
    k,short,store = Branch(lib),Branch(lib),Store(leaf)
    before = Tree()
    depths = Counter()
    plus = both = 0
    raw = EMPTY
    for i,r in enumerate(rows):
        state,total = restore(raw,pin(raw),i)
        full = before.evidence()
        t = expand(state)
        ensure(before.data==t.data and before.edges==t.edges and full==t.evidence(),"prefix restore")
        for p,n,s in r:
            expected = before.predict(p,k)[0][-1]
            got,d = predict(t,p,short)
            ensure(got==expected,"quantized probability changed")
            plus += int(p not in t.data)
            both += int(p not in t.data and p[:-1] in t.data)
            depths[d] += 1
        out = store.apply(raw,pin(raw),i,r)
        for p,n,s in r:
            before.add(p,n,s)
        ensure(HEADER.unpack_from(out)[-1]==total+sum(n for p,n,s in r),"lost rows")
        raw = out
    decoded = expand(restore(raw,pin(raw),len(rows))[0])
    ensure(decoded.data==before.data and decoded.evidence()==before.evidence(),"last state")
    return dict(tasks=len(rows),new_paths=plus,last_coordinate_forks=both,
                logical_nodes=len(before.data),flat_count_bytes=8*len(before.data),
                checkpoint_bytes=len(raw),checkpoint_sha256=pin(raw).hex(),
                histogram={str(i):n for i,n in depths.items()},leaf_calls=store.calls,
                full_mixture_votes=9*sum(depths.values()),compact_mixture_votes=short.calls)


def run(lib,leaf):
    edges = tests(Store(leaf))
    streams = {k:compare(v,lib,leaf) for k,v in unpack(gzip.decompress(data())).items()}
    rng = random.Random(61224108)
    forks = []
    for i in range(96):
        path = decode(rng.randrange(LIMIT//2)*2)
        other = path[:-1]+(1,)
        forks.extend([[(path,3,2)], [(other,4,1)], [(path,1,1),(other,1,0)]])
    stress = compare(forks,lib,leaf)
    ensure(stress["last_coordinate_forks"]>0,"coverage")
    return dict(accepted=edges,panels=streams,forced_forks=stress)


if __name__=="__main__":
    print(json.dumps(run(*map(Path,sys.argv[1:])),indent=2,sort_keys=True))
