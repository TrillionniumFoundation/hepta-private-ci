"""Unsigned likelihood-ratio updates with one ordered record per terminal event."""
import math
import struct
from fractions import Fraction as F
from ..solver import check

Q = 1<<20
UNIT = 1<<24
CELLS = 8
TASKS = 256
CAP = 1000*UNIT
LOCAL = CELLS*CAP
RULES = ("pooled","single","mean","adjusted","uncorrected")
FRAME = struct.Struct("<BBII")


def report(x,p,y):
    check(0<=x<=1 and 0<=p<=1 and type(y) is int and y in (0,1))
    pred = max(1,min(Q-1,math.floor(x*Q+.5)))
    upper = math.ceil((F(p) if y else 1-F(p))*Q)
    return (pred if y else Q-pred),min(Q,upper+1)


def step(s,n,d,limit):
    check(all(type(v) is int for v in (s,n,d,limit)))
    check(0<=s<=limit<=LOCAL and 0<n<Q and 0<d<=Q)
    return min(limit,s*n//d)


def wire(rows):
    check(len(rows)==TASKS)
    output=bytearray()
    for i,(q,u) in enumerate(rows):
        check(type(q) is int and type(u) is int and 0<q<Q and 0<u<=Q)
        output.extend(FRAME.pack(i//CELLS,i%CELLS,q,u))
    return bytes(output)


def decode(frame):
    check(type(frame) is bytes and len(frame)==TASKS*FRAME.size)
    result=[]
    for i,(slot,node,q,u) in enumerate(FRAME.iter_unpack(frame)):
        check((slot,node)==divmod(i,CELLS) and 0<q<Q and 0<u<=Q)
        result.append((q,u))
    return result


def decisions(frame):
    # Check the whole window before enabling any action. Keep the 8x cap
    # until a complete round reaches the mean threshold.
    rows = decode(frame)
    hit = dict.fromkeys(RULES,0)
    joint = UNIT
    local = [UNIT]*CELLS
    for i,(q,u) in enumerate(rows):
        j=i%CELLS
        joint=step(joint,q,u,CAP)
        local[j]=step(local[j],q,u,LOCAL)
        if joint>=CAP and not hit["pooled"]:
            hit["pooled"]=i+1
        if j==0 and local[0]>=CAP and not hit["single"]:
            hit["single"]=i+1
        if j==CELLS-1 and sum(local)>=LOCAL and not hit["mean"]:
            hit["mean"]=i+1
        if local[j]>=LOCAL and not hit["adjusted"]:
            hit["adjusted"]=i+1
        if local[j]>=CAP and not hit["uncorrected"]:
            hit["uncorrected"]=i+1
    return hit
