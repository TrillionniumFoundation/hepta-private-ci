"""Compute every structure on every panel before any evaluation against the true population law."""
from collections import Counter
from fractions import Fraction as Q
from math import comb,prod
import json
from pathlib import Path
import sys

import numpy as np

from . import kernel as k

c,m,p,t,check = k.c,k.m,k.p,k.c.t,k.check
x,HERE = m.x,k.HERE
MODELS = ("one","hidden","independent","loose","combined","fast","empirical")
STRATEGIES = ("all","half")
FILES = ("PLAN.md","compact.py","kernel.py","structure.cc","test_kernel.py","predict.py","test_predict.py",
         "evaluate.py","test_evaluate.py","../student_teacher_empirical/selection.json",
         "../student_teacher_empirical/evaluate.py","../student_teacher_empirical/mixture.py",
         "../student_teacher_empirical/prior.py","../student_teacher_empirical/protocol.py")


def identity():
    return {name:x.digest((HERE/name).read_bytes()) for name in FILES}


def source(trial,name,index,lookup):
    profiles,order = t.setup(trial,name,index)
    data = bytearray()
    for person,(rate,size) in enumerate(profiles):
        rng = t.rng(trial,name,index,"events",person)
        actor = t.rng(trial,name,index,"teacher",person).randrange(x.b.N)
        for _ in range(m.N):
            event = t.t.panel.draw(rng,rate,size)
            code = lookup[event][actor][0]
            data.append(code)
            actor = (actor+1+code)%x.b.N
    return bytes(data),t.digest(profiles,order)


def exact(records,selection,force=None):
    # Sparse exact allocation polynomial. Optional constraint on one device.
    cap = len(records)//3
    terms = {(0,0,0):1}
    for index,record in enumerate(records):
        nxt = Counter()
        for h,coefficient in terms.items():
            for slot,column in enumerate(selection):
                if h[slot]>=cap or (force and force[0]==index and force[1]!=slot):
                    continue
                key = list(h)
                key[slot] += 1
                nxt[tuple(key)] += coefficient*record[column]
        terms = nxt
    return terms[(cap,cap,cap)]


def audit(fn,records,ratios):
    check(len(records)==48)
    tri = (1,19,80)
    triples = np.asarray([tri],dtype=np.int32)
    floating,posterior = k.evaluate(fn,ratios,True,triples)
    total = exact(records,tri)
    full = comb(48,16)*comb(32,16)*prod(max(row) for row in records)
    # Convert through the exact fraction to avoid decimal-digit limits for large integers.
    def represent(a,b):
        check(0<a<=b)
        scale = b.bit_length()-a.bit_length()+80
        approx = (a<<scale)//b
        return np.ldexp(k.F(str(approx)),-scale)
    check(abs(floating/represent(total,full)-1)<k.F("1e-13"))
    forced = [exact(records,tri,(17,j)) for j in range(3)]
    check(sum(forced)==total)
    for column,amount in zip(tri,forced,strict=True):
        check(abs(posterior[17,column]/represent(amount,total)-1)<k.F("1e-13"))
    def digest(num):
        return x.digest(num.to_bytes((num.bit_length()+7)//8,"little"))
    return dict(bits=total.bit_length(),full=digest(total),assigned=[digest(v) for v in forced])


def policies(fn,indices,previous,audit_first):
    elapsed = {}
    def measure(label,call,*args):
        start = x.source.timestamp()
        result = call(*args)
        elapsed[label] = x.source.interval(start,x.source.timestamp())
        return result
    def send():
        frames = [c.pack(tuple(map(int,np.bincount(row,minlength=5)))) for row in indices[:,:m.B]]
        return [c.unpack(frame) for frame in frames]
    h = measure("codec",send)
    def terms():
        values = [p.prior.relative(row) for row in h]
        return values,k.array(values)
    records,ratios = measure("ratios",terms)
    one,independent = measure("known",k.known,ratios)
    balanced = measure("balanced",k.evaluate,fn,ratios,True)
    loose = measure("loose",k.evaluate,fn,ratios,False)
    combined,exact_weights = k.average(one,balanced,independent)
    fast,fast_weights = k.average(one,loose,independent)
    def fit():
        prior = p.prior.fit(np.asarray([p.prior.quantize(row) for row in records],dtype=np.int64))
        check(x.digest(prior.astype("<u4").tobytes())==previous["priors"])
        mass = prior*ratios
        return prior,mass/mass.sum(axis=1,keepdims=True)
    empirical,posterior = measure("empirical",fit)
    observed = (one[1],balanced[1],independent[1],loose[1],combined,fast,posterior)
    check(len(observed)==len(MODELS))
    variants = {}
    table = m.tabulate(m.reference_tape(indices))
    before = x.source.timestamp()
    for name,row in zip(MODELS,observed,strict=True):
        projected = k.projected(row)
        prior_key = None
        if name in ("independent","empirical"):
            basis = [p.prior.BASE]*m.P if name=="independent" else empirical
            exact_weights_ref = np.asarray([p.prior.posterior(v,w)[0]
                                            for v,w in zip(records,basis,strict=True)],dtype=np.int64)
            check(np.max(np.abs(projected-exact_weights_ref))<=1)
            projected = exact_weights_ref
            prior_key = ("known","known_protected") if name=="independent" else ("learned","protected")
        details = dict(prediction=k.means(row))
        for j,version in enumerate(STRATEGIES):
            allocation = 2*projected if j==0 else projected+np.asarray(p.prior.FIXED,dtype=np.int64)
            stops,totals = m.decisions(table,allocation)
            record = dict(first=stops.tolist(),model=x.digest(allocation.astype("<u4").tobytes()),
                          scores=x.digest(totals.astype("<i8").tobytes()))
            if prior_key:
                check(record==previous["records"][prior_key[j]])
            details[version] = record
        variants[name] = details
    elapsed["projection_and_stop"] = x.source.interval(before,x.source.timestamp())
    diagnostic = measure("exact",audit,fn,records,ratios) if audit_first else None
    return dict(variants=variants,exact=diagnostic,combined=k.binary(exact_weights),fast=k.binary(fast_weights)),elapsed


def run():
    files = identity()
    start = x.source.timestamp()
    locked = json.loads((t.HERE/"selection.json").read_bytes())
    trial,seed = t.seed()
    check(locked["files"]==t.identity() and locked["seed"]==seed)
    cert,lookup = x.source.cert.build()
    check(json.loads(json.dumps(cert))==json.loads((x.source.HERE/"certificate.json").read_bytes()))
    costs = dict(source=x.source.interval(start,x.source.timestamp()))
    packets = c.verify()
    noted = x.source.timestamp()
    results = {}
    totals = {}
    with k.library() as (fn,compiler):
        costs["build"] = x.source.interval(noted,x.source.timestamp())
        for name in t.CONDITIONS:
            sessions = []
            for j,previous in enumerate(locked["panels"][name]):
                check(j<t.PANELS)
                raw,binding = source(trial,name,j,lookup)
                check(binding==previous["binding"] and x.digest(raw)==previous["selected"]["input"])
                data,elapsed = policies(fn,m.r.project(raw),previous["selected"],j==0)
                sessions.append(data)
                for phase,clock in elapsed.items():
                    totals.setdefault(phase,Counter()).update(clock)
            check(len(sessions)==t.PANELS)
            results[name] = sessions
    check(files==identity() and locked["files"]==t.identity())
    costs["phases"] = totals
    costs["all"] = x.source.interval(start,x.source.timestamp())
    return dict(files=files,report=packets,compiler=compiler,panels=results),costs


if __name__=="__main__":
    report,clock = run()
    with Path(sys.argv[1]).open("x") as f:
        print(json.dumps(clock,sort_keys=True,indent=2),file=f)
    print(json.dumps(report,sort_keys=True,indent=2))
