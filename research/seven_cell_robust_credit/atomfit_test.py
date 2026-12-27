"""Reconstruct one sensor word per world and replay every count configuration."""
from hashlib import sha256
import json
import os
from pathlib import Path
import sys

from catalog_prior import check, parameters, L
from minimax_catalog import SIZES, CATALOG, GRID, nearest
from quarter_bare import mapped


BAD = 2**64-1
PIN = "dc82c2a8f5991c7ca1514756df3c309d9a9ec35c2c3a60a58afd87dacf848a23"


def exercise(f):
    sensor,memory,estimate = f["atom_sensor"],f["atom_memory"],f["atom_fit"]
    calls = dict(sensor=0,memory=0,estimate=0)
    digest = sha256()
    configs = 0
    lookup = {(n,d):nearest(GRID*d,n) for n in SIZES for d in range(n+1)}
    for r,den,gamma in CATALOG:
        terminal = [parameters(r,den,j)[2:] for j in (-1,0,1)]
        words = [sensor(round(-a*2**40),round(b*2**40)) for a,b in terminal]
        calls["sensor"] += 3
        center = (words[0]+4)//8
        check(center==r+256 and words==[center*8+j for j in (-1,0,1)])
        for n in SIZES:
            for a in range(n+1):
                for b in range(n-a+1):
                    c = n-a-b
                    obs = [words[0]]*a+[words[1]]*b+[words[2]]*c
                    for reverse in (False,True):
                        if reverse:
                            obs.reverse()
                        selected = (obs[0]+4)//8
                        state = 0
                        total = 0
                        for t,w in enumerate(obs,1):
                            state = memory(selected,state,w)
                            total += w+1-8*selected
                            check(state==128*t+total)
                        calls["memory"] += n
                        out = estimate(selected,state)-(1<<33)
                        calls["estimate"] += 1
                        offset = lookup[n,abs(c-a)]
                        expected = (r<<25)+(offset if c>=a else -offset)
                        check(out==expected and -L<=out<=L)
                        digest.update(out.to_bytes(8,"big",signed=True))
                    configs += 1
    invalid = 0
    def fail(value):
        nonlocal invalid
        check(value==BAD)
        invalid += 1
    for args in [(0,0),(0,7),(1,1),(BAD,1),(1,BAD),(1<<39,1),(1,1<<39)]:
        fail(sensor(*args))
    center = 265
    for x in (0,202,204,256,310,BAD):
        fail(memory(x,0,8*center))
        fail(estimate(x,128))
    for code in (0,center*8-2,center*8+2,8*247,BAD):
        fail(memory(center,0,code))
    for t in range(49):
        base = t*128
        for off in (0,t,2*t):
            if t not in SIZES:
                fail(estimate(center,base+off))
        for off in (2*t+1,127):
            fail(estimate(center,base+off))
            fail(memory(center,base+off,8*center))
    for state in (48*128,48*130,BAD):
        fail(memory(center,state,center*8))
    fail(estimate(center,BAD))
    return dict(catalogs=len(CATALOG),orders=2,configurations=configs,calls=calls,
                rejections=invalid,outputs=digest.hexdigest(),image=PIN)


if __name__=="__main__":
    owned = []
    try:
        print(json.dumps(exercise(mapped(Path(sys.argv[1]),PIN,"atomfit",owned)),sort_keys=True))
    finally:
        for fd in owned:
            os.close(fd)
