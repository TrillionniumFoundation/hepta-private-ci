"""Pointwise bit checks, mask enumeration and uncertainty-box qualification."""
from collections import Counter
import ctypes as ct
from fractions import Fraction as F
from hashlib import sha256
from itertools import product
import json
import math
from pathlib import Path
import random
import struct
import sys

from share_core import BAD,digest,encode,require
from terminal_boxes import Decoder,ERROR,S,robust,winner
from terminal_oracle import SIGN,as_float,nearest,oracle,rational,terminal,word


def inputs():
    tiny = as_float(1)
    masses = [-0.0,0.0,tiny,as_float(1<<52),0.125,1/7,0.25,0.5,0.6,0.75,6/7,1.0]
    for p in [0.5,1/7,6/7,1.0]:
        masses.append(math.nextafter(p,0.0))
        if p<1:
            masses.append(math.nextafter(p,1.0))
    costs = [-0.0,0.0,tiny,0.25,0.5,1.0,math.nextafter(1.0,2.0),2.0]
    etas = [-1.0,-0.5,-tiny,-0.0,0.0,tiny,0.25,0.5,math.nextafter(1.0,0.0),1.0,2.0,3.0]
    yield from product(masses,costs,etas)
    rng = random.Random(64126)
    for j in range(4096):
        if j%2:
            yield rng.random(),2*rng.random(),4*rng.random()-1
        else:
            q = as_float(rng.randint(0,word(1.0)))
            c = as_float(rng.randint(0,word(2.0)))
            yield q,c,as_float(rng.randint(0,word(3.0)))


def invalid(decoder):
    rows = [(-1,0,0,7),(2,0,0,7),(0,-1,0,7),(0,3,0,7),
            (0,0,4,7),(0,0,-2,7),(0,0,0,0),(0,0,0,8)]
    for value in [math.nan,math.inf,-math.inf]:
        for j in range(3):
            row = [0,0,0,7]
            row[j] = value
            rows.append(row)
    out = (ct.c_double*4)(88,89,90,91)
    for row in rows:
        require(decoder.native(*row,out)==-1 and list(out)==[88,89,90,91],"invalid")
    reject = [(0,2*S+1),(S+1,0),(BAD,BAD),(0,BAD),(BAD,0)]
    for z in reject:
        require(decoder.step(*z)==BAD,"domain reject")
    for x in [F(1,1<<1075),F(3,1<<1075),F((1<<53)-1,1<<1075),1+F(1,1<<53),
              1+F(3,1<<53),2-F(1,1<<53)]:
        for y in (x,-x):
            require(nearest(y)==word(float(y)), "ties")
    return [len(rows),len(reject)]


def points(decoder):
    h = sha256()
    counter = Counter()
    peak = [F(0)]*4
    for p,c,t in inputs():
        words = tuple(map(word,(p,c,t)))
        reals = tuple(map(rational,words))
        expected = oracle(*words)
        fp = list(map(rational,expected))
        exact = terminal(*reals)
        for j,(got,target) in enumerate(zip(fp,exact,strict=True)):
            peak[j] = max(peak[j],abs(got-target))
            require(peak[j]<=ERROR, "float envelope")
        vertices = decoder.vertices(*[(v,v) for v in reals])
        for q,y,scores in vertices:
            _,_,put,call = terminal(F(q,S),F(y,S)-1,0)
            require(scores==(0,put*S*S,call*S*S), "vertex utility")
        counter["points"] += 1
        h.update(struct.pack(">7Q",*words,*expected))
        counter["signed_zeros"] += expected.count(SIGN)
        for mask in range(1,8):
            selected,observed = decoder.sequential(p,c,t,mask)
            require(expected==observed and selected==winner((0,*fp[2:]),mask),"bits")
            target = winner((0,*exact[2:]),mask)
            certificate = robust(vertices,mask)
            counter["masks"] += 1
            counter["disagree"] += int(selected!=target)
            if certificate is not None:
                require(certificate==selected==target,"certified")
                counter["certified"] += 1
            else:
                counter["undecided"] += 1
            h.update(bytes((mask,selected,target,3 if certificate is None else certificate)))
    return dict(checks=dict(counter),max_error=list(map(float,peak)),trace=h.hexdigest())


def boxes(decoder):
    counter = Counter()
    rng = random.Random(632)
    for j in range(768):
        intervals = []
        for a,b in [(0,1),(0,2),(-1,3)]:
            start = F(rng.randint(a*256,b*256),256)
            end = min(F(b),start+F(rng.randint(0,64),256))
            intervals.append((start,end))
        v = decoder.vertices(*intervals)
        masks = [robust(v,mask) for mask in range(1,8)]
        counter["boxes"] += 1
        counter["decisive_masks"] += sum(m is not None for m in masks)
        for args in product(*[(a,(a+b)/2,b) for a,b in intervals]):
            scores = (0,*terminal(*args)[2:])
            for mask,pred in enumerate(masks,1):
                if pred is not None:
                    require(winner(scores,mask)==pred, "interior")
                    counter["interior_checks"] += 1
    return dict(counter)


def run(folder):
    decoder = Decoder(folder)
    negatives = invalid(decoder)
    exact = points(decoder)
    ranges = boxes(decoder)
    # With both endpoints x=-1 and x=1 the high side wins, but at x=0 STOP wins.
    uncertain = decoder.vertices((F(3,5),F(3,5)),(0,2),(1,1))
    require(robust(uncertain,7) is None,"interior veto")
    check = [winner(scores,7) for q,y,scores in uncertain]
    require(set(check)=={0,2},"both regimes")
    return dict(hia_calls=decoder.calls,points=exact,boxes=ranges,rejected=negatives,
                hinge=check,automated_effects=False,
                hia=json.loads((folder/"build.json").read_bytes())["hia"])


if __name__=="__main__":
    sys.stdout.buffer.write(encode(run(Path(sys.argv[1]))))
