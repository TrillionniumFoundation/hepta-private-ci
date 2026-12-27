"""Independent rational check of offline bounds. Uses no torch or solver.

The mathematical plant is evaluated at the exact binary values of the sampled
exogenous path, with exact decimal coefficients. Floating rollout comparisons
are measurements. The inequalities here apply to the real recurrence.
"""
import hashlib
import json
from fractions import Fraction as F
from pathlib import Path
import sys

import numpy as np

from cross_inputs import SEEDS, check, plant, settings, sha


PRICE = F(1,180)
SCALE = 2**28
DT = F(1,10)
DAMP = F(7,10)
STIFF = F(3,20)


def tangent(data, control):
    x = F(data.initial_position)
    v = F(data.initial_velocity)
    loss = F(0)
    derivatives = []
    for f,y,u in zip(data.forces,data.targets,control,strict=True):
        v += DT*(F(float(f))+u-DAMP*v-STIFF*x)
        x += DT*v
        excess = x-max(-1,min(x,1))
        e = x-F(float(y))
        loss += (e*e+excess*excess/5)/64
        derivatives.append((e+excess/5)/32)
    dx,dv = F(0),F(0)
    gradient = []
    for q in reversed(derivatives):
        dx += q
        dv += DT*dx
        gradient.append(DT*dv)
        dx -= STIFF*DT*dv
        dv *= 1-DAMP*DT
    gradient.reverse()
    intercept = loss-sum(a*b for a,b in zip(control,gradient,strict=True))
    cost = loss+PRICE*sum(map(abs,control))
    return cost,intercept,gradient


def take(v):
    vals = sorted([max(0,x) for x in v],reverse=True)
    return [sum(vals[:j],F(0)) for j in range(10)]


def certify(pair, rows, shared):
    controls = [[F(int(q),SCALE) for q in r] for r in rows]
    for u in controls:
        check(max(map(abs,u)) <= 1 and sum(map(abs,u)) <= 9)
    check(controls[0][:shared] == controls[1][:shared])
    a,b = [tangent(item,c) for item,c in zip(pair,controls,strict=True)]
    g,h = a[2],b[2]
    left = take(abs(g[j]+h[j])-2*PRICE for j in range(shared))
    tail_a = take(abs(z)-PRICE for z in g[shared:])
    tail_b = take(abs(z)-PRICE for z in h[shared:])
    gain = max(left[i]+tail_a[9-i]+tail_b[9-i] for i in range(10))
    low = (a[1]+b[1]-gain)/2
    high = (a[0]+b[0])/2
    check(low<=high)
    return low,high


def outward(a,b):
    check(a<=b)
    return [(a*10**12).__floor__(),(b*10**12).__ceil__()]


def run(folder):
    raw = (folder/"plant_witness.bin").read_bytes()
    cloud = json.loads((folder/"plant_device.json").read_bytes())
    check(sha(raw)==cloud["sha256"] and len(raw)==cloud["bytes"]==262144)
    check(cloud["steps"]==4096 and cloud["peak_gpu_bytes"]>0 and "T4" in cloud["gpu"])
    w = np.frombuffer(raw,dtype="<i4").reshape(2,256,2,64)
    config = settings()
    idx = hashlib.sha256()
    results = []
    for i,seed in enumerate(SEEDS):
        q = dict(config,seeds=[seed]*4)
        paths = [plant.make_scenario(q,k) for k in range(4)]
        p = paths[0]
        for a in ([p.initial_position,p.initial_velocity],p.forces,[v.targets for v in paths]):
            idx.update(np.asarray(a,dtype="<f8").tobytes())
        for family,shared in [(0,32),(2,1)]:
            pair = paths[family:family+2]
            check(np.array_equal(pair[0].targets[:shared],pair[1].targets[:shared]))
            check(pair[0].targets[shared]!=pair[1].targets[shared])
            check(np.array_equal(pair[0].forces,pair[1].forces))
            row = []
            for m in (0,1):
                k = 128*m+2*i+family//2
                sides = [certify(pair,w[j,k],shared if m else 0) for j in (0,1)]
                row.append((max(x[0] for x in sides),min(x[1] for x in sides)))
                check(row[-1][0]<=row[-1][1])
            results.append(row)
    check(idx.hexdigest()==cloud["source_inputs"])
    report = {}
    for name,rs in [("both",results),("constant_reversal",results[::2]),("two_switch_ramp",results[1::2])]:
        n = len(rs)
        avg = [[sum(v[m][j] for v in rs)/n for j in range(2)] for m in range(2)]
        (a,b),(c,d) = avg
        check(a<=d)
        report[name] = dict(separate=outward(a,b),common=outward(c,d),
                            necessary_cost=outward(max(F(0),c-b),d-a),
                            positive_pairs=sum(r[1][0] > r[0][1] for r in rs),pairs=n)
    return dict(scale=10**12, bounds=report, rows=[[outward(*v) for v in r] for r in results],
                device_sha256=sha((folder/"plant_device.json").read_bytes()),
                witness_sha256=sha(raw))


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1])),sort_keys=True,separators=(",",":")))
