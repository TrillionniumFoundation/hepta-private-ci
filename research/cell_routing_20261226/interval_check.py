"""Deterministic, bounded differential corpus. No external inputs."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
from random import Random
from statistics import median
import sys
from time import perf_counter_ns as clock

from interval_runtime import (Kernel,HEAD,CHOOSE,PAIR,WORD,MAX,JOIN,PICK,CAP,TOP,OFFSET,
                              proposal,selection,solve,pick,check)


def headers():
    yield "tiny",b"",0,0
    valid = proposal(7,2,1,[(7,0,1,5,9),(7,0,2,5,11)])
    for i in range(len(valid)):
        yield "cut",valid[:i],32,32
    for out,work in [(31,32),(32,31),(0,0),(32,32),(37,54)]:
        yield "space",valid,out,work
    for d,c,m in [(0,0,1),(4097,0,1),(1,4097,1),(1,0,0),(1,0,16777217)]:
        yield "size",HEAD.pack(JOIN,4,d,c,m),32,32
    yield "tag",HEAD.pack(PICK,3,1,0,1),16,16
    yield "zero",HEAD.pack(JOIN,0,1,0,1),16,16
    yield "over",valid+b"x",32,32
    yield "empty",proposal(9,MAX,1<<24,[]),16*MAX,16*MAX
    clean = [(1,j,1,100,100+j) for j in range(MAX)]
    yield "all",proposal(1,MAX,1,clean),16*MAX,16*MAX
    for bad in [(1,MAX,1,1,1),(2,1,2,1,8),(1,0,0,1,1),(1,0,3,1,1),
                (1,0,2,TOP+1,TOP),(1,1,1,0,TOP+1),(1,1,2,3,3),(1,0,1,0,TOP)]:
        yield "late",proposal(1,MAX,1,clean[:-1]+[bad]),16*MAX,16*MAX
    for x,y,m in [(0,0,1),(0,CAP-1,1),(0,CAP,1),(TOP,0,1),(TOP,TOP,1<<24),
                  (TOP-1,TOP,1),(TOP,TOP-1,1),(0,0,1<<24),(0,TOP,1<<24)]:
        for direction in (1,2):
            yield "extreme",proposal(3,1,m,[(3,0,direction,x,y)]),16,16


def choices():
    w = PAIR.pack(CAP,CAP)+PAIR.pack(0,CAP)
    valid = selection(w,[(TOP,1),(TOP,1),(TOP,2)])
    for j in range(len(valid)):
        yield "cut",valid[:j],16,0
    for out in (0,1,15,16,17):
        yield "space",valid,out,9
    for cols,n in ((1,0),(0,1),(4097,1),(1,4097),(TOP,TOP)):
        yield "size",CHOOSE.pack(PICK,cols,n),16,0
    yield "tag",CHOOSE.pack(JOIN,1,1)+w,16,0
    yield "over",valid+b"x",16,0
    yield "tie",selection(w,[(0,0),(0,2)]),16,1
    yield "empty_edit",selection(w,[(TOP,0)]),16,0
    yield "max",selection(PAIR.pack(CAP,CAP)*MAX,[(TOP,j+1) for j in range(MAX)]),16,0
    for odd in ((0,3),(TOP+1,2),(1,1<<63)):
        yield "late",selection(w,[(TOP,1)]*(MAX-1)+[odd]),16,0
    for pair in ((CAP+1,CAP+1),(1,0),(2,CAP+1)):
        yield "unused",selection(w+PAIR.pack(*pair),[(1,2)]),16,0


def corpus(folder):
    join = Kernel(folder,"join_interval")
    choose = Kernel(folder,"select_interval")
    stats = Counter()
    record = sha256()

    def compare(kind,subject,name,data,n,s):
        status,out = subject.checked(data,n,s)
        stats[f"{kind}_{status}"] += 1
        record.update(sha256(data).digest()+sha256(out).digest()+bytes([status]))
        return status,out
    for row in headers():
        compare("join",join,*row)
    for row in choices():
        compare("select",choose,*row)
    rng = Random(52857)
    reversed_ok = 0
    for _ in range(1536):
        dims = rng.randrange(1,49)
        scope = rng.randrange(1,1<<63)
        margin = rng.choice((1,17,1<<12,1<<24))
        x = [rng.randrange(CAP//2) for _ in range(dims)]
        rows = []
        for i in range(rng.randrange(65)):
            key = rng.randrange(dims)
            sign = rng.randrange(1,3)
            raw = rng.randrange(OFFSET//4,OFFSET)
            delta = rng.randrange(1000)
            other = raw+x[key]+(delta+margin if sign==2 else -delta-margin)
            rows.append((scope,key,sign,raw,other))
        if rng.randrange(4)==0:
            rows += [(scope,0,1,11,19),(scope,0,2,11,19)]
        args = proposal(scope,dims,margin,rows)
        n = 16*dims
        v = compare("join",join,"random",args,n+1,n+3)
        again = proposal(scope,dims,margin,list(reversed(rows))+rows)
        need = compare("join",join,"duplicate",again,n,n)
        check(v==need,"idempotence")
        reversed_ok += 1
        if not v[0]:
            candidates = [(rng.randrange(1<<32),rng.randrange(dims+1))
                          for j in range(rng.randrange(1,76))]
            state = selection(v[1],candidates)
            compare("select",choose,"random",state,21,7)
    return dict(counts=dict(stats),reverse_repeat=reversed_ok,corpus=record.hexdigest())


def timing(folder):
    join = Kernel(folder,"join_interval")
    choose = Kernel(folder,"select_interval")
    results = {}
    for n,repeats in ((2,2000),(64,500),(1024,50),(4096,20)):
        width = min(n,64)
        v = proposal(541,width,1,[(541,j%width,1,6,12+j) for j in range(n)])
        b = solve(v,16*width,16*width)[1]
        u = selection(b,[(OFFSET+j,1+j%width) for j in range(n)])
        for label,k,p,out,work in (("join",join,v,len(b),len(b)),("select",choose,u,16,0)):
            status,reference = k.checked(p,out,work)
            check(status==0,"feasible")
            args,check_data = k.bind(p,out,work)
            native,host,regular = [],[],[]
            for _ in range(5):
                t = clock()
                for _ in range(repeats):
                    check(k.fn(*args)==0,"native")
                native.append((clock()-t)//repeats)
                check(check_data(len(reference),work)==reference,"warm")
                t = clock()
                for _ in range(repeats):
                    value = k.once(p,out,work)
                host.append((clock()-t)//repeats)
                check(value==reference,"boundary")
                t = clock()
                for _ in range(repeats):
                    status,data = k.reference(p,out,work)
                regular.append((clock()-t)//repeats)
                check(status==0 and data==reference,"reference")
            results[f"{label}_{n}"] = dict(iterations=repeats,width=width,prebound_ns=native,
                                          buffers_ns=host,python_ns=regular)
    return results


if __name__=="__main__":
    root = Path(sys.argv[1]).resolve()
    print(json.dumps(corpus(root),sort_keys=True,separators=(",",":")))
    if sys.argv[2:]==["timing"]:
        print(json.dumps(timing(root),sort_keys=True,separators=(",",":")))
