"""A posteriori integer-only margin guard from quantized tensors, without reference logits."""
from fractions import Fraction
import hashlib
import itertools
import json
import math
import sys

sys.dont_write_bytecode = True
import numpy as np
from fixed import D, HERE, Q, H, consumer, quant
from verify import args, load, pin, sha

DELTA = Fraction(21, Q)
LIMIT = 4096


def guard_radius(rho):
    seed = Fraction(25,2)*DELTA + Fraction(1,2*Q)+Fraction(20*50,H)
    neighbors = Fraction(25,2)*DELTA + Fraction(12,2*Q)+Fraction(24*50,H)+rho
    return (seed+3*neighbors)/4


def soft(values, table):
    scores = [int(x) for x in values]
    top = max(scores)
    e = []
    for v in scores:
        delta = top-v
        x = H
        for j in range(delta.bit_length()):
            if delta & (1<<j):
                x = (x*table[j]+H//2)//H
        e.append(x)
    scale = sum(e)
    return np.array([(v*Q+scale//2)//scale for v in e], np.int64)


def norms(q):
    squares = (q.astype(np.int64)**2).sum(1)
    return bool((squares <= (10201*Q*Q)//10000).all())


def guard(dots, first13, seed, field, z, table, radius):
    # The caller checks fixed-point norms. Only integers enter the guard.
    top = int(z.argmax())
    required = 8*Q*Q*radius
    bound = 42*Q
    if int(dots[first13[11]]-dots[first13[12]]) > bound:
        if int(z[top])-int(np.partition(z,-2)[-2]) > required:
            return "strict_gap", 1
        return "margin", 1
    must = set(np.flatnonzero(dots > dots[first13[12]]+bound).tolist())
    can = set(np.flatnonzero(dots >= dots[first13[11]]-bound).tolist())
    assert must <= can and len(must) <= 12 <= len(can)
    n = math.comb(len(can)-len(must),12-len(must))
    if n > LIMIT:
        return "too_many", n
    for sub in itertools.combinations(sorted(can-must),12-len(must)):
        use = sorted(must)+list(sub)
        p = soft(dots[use],table)
        scores = Q*seed.astype(np.int64)+3*(p@field[use])
        gap = int(scores[top])-max(int(v) for i,v in enumerate(scores) if i!=top)
        if gap <= required:
            return "margin_or_neighbor", n
    return "all_neighbor_sets", n


def evaluate(cpu, table, a,x,c,y,v,rho):
    for data in (a,x,c):
        assert norms(quant(data))
    qx, qc, ix, seed, mix, z, pred = cpu.scores(a,x,c,y,v)
    vq = quant(v).astype(np.int64)
    radius = guard_radius(rho)
    certified, ambiguous, rejected = 0, [], []
    total, strict = 0,0
    for i,row in enumerate(qx):
        expected = soft(row[ix[i,:12]],table)
        exact = soft([int(qc[i,y==j].max()) for j in range(10)],table)
        assert np.array_equal(expected, mix[i]) and np.array_equal(exact,seed[i])
        status, count = guard(row,ix[i],seed[i],vq,z[i],table,radius)
        total += count
        if status == "strict_gap":
            strict += 1
        else:
            ambiguous.append(dict(row=i,count=count,status=status))
        if status in ("strict_gap","all_neighbor_sets"):
            certified += 1
        else:
            rejected.append(i)
    return dict(rows=len(a), norm_ceiling="101/100", delta_numerator=DELTA.numerator,
                delta_denominator=DELTA.denominator, radius_upper=float(np.nextafter(float(radius),np.inf)),
                sets_considered_upper=total, strict=strict, certified=certified, exceptions=ambiguous,
                unresolved=rejected, predictions=hashlib.sha256(pred.astype("u1").tobytes()).hexdigest())


def run(data, heads, child):
    assert not norms(np.full((1,D),Q,dtype=np.int32))
    report = pin()
    _,x,c,y,v,a = load(data,heads,child,report)
    primary = json.loads((HERE/"RESULTS.json").read_bytes())
    assert sha(child/"field.f32")==primary["field_sha256"]
    for key,digest in primary["sources"].items():
        assert sha(HERE/key)==digest
    f = primary["field"]["f32"]
    rho = Fraction(f["upper_numerator"], f["upper_denominator"])+Fraction(1,2*Q)
    table = json.loads((HERE/"EXP_Q56.json").read_text())
    with consumer(table) as cpu:
        out = evaluate(cpu,table,a,x,c,y,v,rho)
        assert out["predictions"]==primary["q24_predictions"]
        unit=np.zeros((1,D))
        unit[0,0]=1
        toy=unit.repeat(13,0)
        toy[:12,0], toy[:12,1]=np.cos(2e-5),np.sin(2e-5)
        demo=evaluate(cpu,table,unit,toy,unit.repeat(10,0),np.arange(10),np.eye(10)[[0]*6+[1]*7],Fraction(0))
        assert demo["unresolved"]==[0]
    return dict(scope="All real vectors in fixed Q24 bins. Graph field and source quantities held fixed.",
                main=out, near_tie=demo, max_subset_enumeration=LIMIT,
                sources={p:sha(HERE/p) for p in ("gate.py","RESULTS.json")})


if __name__=="__main__":
    print(json.dumps(run(**args()),sort_keys=True,indent=2,allow_nan=False))
