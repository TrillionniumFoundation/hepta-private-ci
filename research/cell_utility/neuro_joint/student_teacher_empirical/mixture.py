"""Conservative mixture thresholds. One binary evidence process per method and device."""
from fractions import Fraction as F
from functools import lru_cache
from hashlib import sha256
from math import factorial
from pathlib import Path
import json

import numpy as np

from ..student_teacher_predictable import evaluate as old

t,r,x,check = old.t,old.r,old.x,old.check
P,N,B,K = r.P,r.N,r.B,r.K
ANCHOR = x.RATES.index(244)
UNIT = x.UNIT
THRESHOLD = x.TARGET+1
WEIGHT = 1<<16
HALF = WEIGHT//2
FACTOR = 1<<24
SCALE = 1<<64
GRID = 1<<10
LIMIT = 12*GRID
DELTA = F(1,100000)
HERE = Path(__file__).parent
FILES = ("PLAN.md","mixture.py","test_mixture.py","prior.py","test_prior.py",
         "../student_teacher_predictable/certificate.json","../student_teacher_predictable/arms.py",
         "../student_teacher_predictable/router.py","../student_teacher_predictable/selection.json")


def identity():
    check(json.loads((x.HERE/"certificate.json").read_bytes())==json.loads(json.dumps(x.certificate())))
    return {name:x.digest((HERE/name).read_bytes()) for name in FILES}


def exp_lower(sign):
    check(sign in (-1,1))
    step = F(sign,GRID)
    subtotal = sum(step**k/factorial(k) for k in range(10))
    tail = step**10/factorial(10)/(1-F(1,11*GRID))
    check(tail*SCALE<1)
    return (subtotal*SCALE)//1


@lru_cache
def lookup():
    data = [0]*(2*LIMIT+1)
    data[LIMIT] = FACTOR
    for sign in (-1,1):
        ratio = exp_lower(sign)
        running = SCALE
        for step in range(1,LIMIT+1):
            running = running*ratio//SCALE
            data[LIMIT+sign*step] = min(WEIGHT*FACTOR,running*FACTOR//SCALE)
    check(data==sorted(data) and data[-1]==WEIGHT*FACTOR and WEIGHT**2*FACTOR<2**63)
    check(F(3*LIMIT*3**12,SCALE)+F(1,FACTOR)<DELTA and F(3,8)**12<DELTA)
    table = np.asarray(data,dtype=np.int64)
    table.setflags(write=False)
    return table


def tabulate(scores):
    grid = (scores-THRESHOLD)//(UNIT//GRID)
    return np.where(grid< -LIMIT,0,lookup()[np.clip(grid+LIMIT,0,2*LIMIT)])


def reference_tape(indices):
    check(indices.shape==(P,N))
    coefficient = x.weights()
    base = coefficient[ANCHOR,indices[:,:B]].sum(axis=1)
    check((base<THRESHOLD).all())
    return base[:,None,None]+coefficient.T[indices[:,B:]].cumsum(axis=1)


def decisions(table,weights):
    check(table.shape==(P,N-B,K) and weights.shape==(P,K) and weights.dtype==np.int64)
    check((weights>=0).all() and (weights.sum(axis=1)==WEIGHT).all())
    totals = (table*weights[:,None,:]).sum(axis=2)
    above = totals>=FACTOR*WEIGHT
    stops = np.where(above.any(axis=1),B+1+above.argmax(axis=1),0)
    return stops,totals


def table_audit():
    lut = lookup()
    index = int(np.searchsorted(lut,2*FACTOR))-LIMIT
    check(lut[LIMIT+index-1]<2*FACTOR<=lut[LIMIT+index] and 0<index<GRID)
    return dict(unit=UNIT,threshold=THRESHOLD,grid=GRID,range=LIMIT,weight=WEIGHT,factor=FACTOR,
                step_minus=exp_lower(-1),step_plus=exp_lower(1),scale=SCALE,
                table_sha256=sha256(lut.astype("<i8").tobytes()).hexdigest(),table_bytes=lut.nbytes,
                above_anchor_units=index*(UNIT//GRID),half_surplus=str(F(index,GRID)),delta=str(DELTA))
