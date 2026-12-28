"""Verify first-path native votes and rebuild Bayesian filtering by joint messages."""
from hashlib import sha256
from pathlib import Path
import sys

import numpy as np

from room_data import check,encode
from site_data import HERE,read
from decay_native import Native,U
from scale_gpu import N,T,PERIODS,DELAYS,populations


def filter_all(x,y,r):
    # Probability of period and index of the NEXT observed bit. At each
    # boundary, pool the completed block's posterior before the next label.
    mass = np.full((N,3,8),1/24,dtype="f8")
    history = [mass.copy()]
    for t in range(T):
        mass *= np.where(x[t]==y[t,:,None],1-r,r)[:,None,:]
        mass /= mass.sum(axis=(1,2),keepdims=True)
        for k,h in enumerate(PERIODS):
            if (t+1)%h==0:
                mass[:,k,:] = mass[:,k,:].mean(axis=1,keepdims=True)
        history.append(mass.copy())
    return history


def independent(x,r,history,lag):
    known,prior,mixed = [],[],[]
    for t in range(T):
        n = max(0,t-lag)
        obs = x[t]*(1-2*r)+r
        weights = history[n]
        probs = weights.sum(axis=-1)
        q = np.sum(obs[:,None,:]*weights,axis=-1)/probs
        for k,h in enumerate(PERIODS):
            if n//h!=t//h:
                q[:,k] = obs.mean(axis=1)
        prior.append(probs)
        known.append(q)
        mixed.append(np.sum(probs*q,axis=1))
    return np.stack(known),np.stack(prior),np.stack(mixed)


def hia(h,x,y,noise,lag):
    output = []
    state = [0]*9
    pending = []
    for t in range(T):
        scores = [U//8*(noise+(8-2*noise)*int(v)) for v in x[t,0]]+[U//2]
        output.append(h.predict(state,scores))
        pending.append(scores)
        if len(pending)>lag:
            state = h.update(state,pending.pop(0),int(y[t-lag,0]))
    check(len(pending)==lag,"pending outcomes")
    return sha256(np.array(output,dtype="<i8").tobytes()).hexdigest()


def validate(libs):
    report = read(HERE/"scale_cpu.json")
    check(report["device"]=="CPU" and report["n"]==N and report["horizon"]==T,"settings")
    h = Native(libs)
    rows = iter(report["rows"])
    scale_wins = {k:0 for k in ("discount","cumulative","fixed","equal")}
    n = 0
    for noise,period,x,b,y in populations():
        k = PERIODS.index(period)
        r = noise/8
        truth = r+(1-2*r)*b
        history = filter_all(x,y,r)
        for lag in DELAYS:
            row = next(rows)
            check((noise,period,lag)==(row["noise"],row["period"],row["lag"]),"roster")
            check(row["first"]==hia(h,x,y,noise,lag),"independent native path")
            all_h,belief,q = independent(x,r,history,lag)
            check(abs(float(belief[:,:,k].mean())-row["true_mass"])<1.e-12,"period belief")
            for name,p in (("known",all_h[:,:,k]),("fixed",all_h[:,:,-1]),("inferred",q)):
                expected = (p-truth)**2+r*(1-r)
                check(abs(float(expected.mean())-row["expected"][name])<1.e-12 and
                      abs(float(((p-y)**2).mean())-row["realized"][name])<1.e-12,
                      "independent forward filter")
            if lag>=period-1:
                check(float(abs(all_h[:,:,k]-(r+(1-2*r)*x.mean(axis=-1))).max())<1.e-13,
                      "no within-block evidence")
            for alt in scale_wins:
                scale_wins[alt] += int(row["expected"]["inferred"]<row["expected"][alt])
            n += 1
    check(n==18 and next(rows,None) is None,"length")
    means = report["means"]
    for key,value in means.items():
        check(abs(value-sum(row["expected"][key] for row in report["rows"])/n)<1.e-14,"pool")
    check(report["passed"]==all(means["inferred"]<means[k] for k in ("cumulative","discount")),
          "primary")
    return dict(joint_marginals=n*N*T,native_rows=n*T,native=h.audit(),wins=scale_wins)


def compare(a,b):
    pairs = 0
    def match(x,y):
        nonlocal pairs
        if isinstance(x,dict):
            check(x.keys()==y.keys(),"fields")
            for k in x:
                if k not in ("seconds","numpy","torch","device"):
                    match(x[k],y[k])
        elif isinstance(x,list):
            for u,v in zip(x,y,strict=True):
                match(u,v)
        elif isinstance(x,float):
            check(abs(x-y)<1.e-11,"floating values")
            pairs += 1
        else:
            check(x==y,"integer streams")
    check(a["device"]=="CPU" and "T4" in b["device"],"device receipts")
    match(a,b)
    return dict(float_pairs=pairs,whole_streams=2*len(a["rows"]))


if __name__=="__main__":
    if len(sys.argv)==2:
        result = validate(Path(sys.argv[1]))
    else:
        result = compare(read(sys.argv[1]),read(sys.argv[2]))
    sys.stdout.buffer.write(encode(result))
