"""Research-only prequential evaluation. Scoring is deliberately outside the write API."""
from secrets import token_bytes
from itertools import zip_longest
from time import perf_counter_ns as clock
from pathlib import Path
import json
import math
import sys

import numpy as np
from ..teachers.fit import collect,fit,HERE,SOURCES,DOMAINS,table
from ..data import require
from .probability import build,levels,evaluate
from .online import State,project
from host.replies.memory import project as expand,predict
from collections import Counter


def verify(model,rows):
    if not rows:
        require(not any(model.mass+model.count+model.width),"empty")
        return 0.
    groups = [[s] for s in rows]
    if len(groups)==1:
        groups = [[rows[0]],[rows[0]]]
    ref = table(groups)
    if len(rows)==1:
        ref = ref[0],ref[1]//2
    book = levels(ref)
    bank = build(book)
    for j,(k,v) in book.items():
        require(dict(zip(k.tolist(),v.tolist()))==model.count[j],"count")
        if j:
            _,_,idx,n,t = bank[j]
            mass,width = dict(zip(idx.tolist(),n.tolist())),dict(zip(idx.tolist(),t.tolist()))
        else:
            mass,width = {0:int(v.sum())},{0:len(k)}
        require(mass==model.mass[j] and width==model.width[j],"context")
    q = ref[0]
    # Compare all maps, a sample of up to 2048 transition scores, and unseen targets.
    ids = q[::max(1,math.ceil(len(q)/2048))]
    queries = np.r_[ids,((ids>>9)<<9)|((ids+1)%257)]
    exact = evaluate(bank,queries,.75)[0]
    fast = [model._prob(int(i)) for i in queries]
    error = float(np.max(np.abs(exact-fast)))
    require(error<1e-13,"score")
    return error


def quantiles(a):
    return [int(x) for x in np.quantile(a,[.5,.95,.99,1])]


def replay(data,alternate,drop):
    stream = [(j,v) for j,x in enumerate(data) for v in x]
    if alternate:
        stream = [(j,v) for pair in zip_longest(*data) for j,v in enumerate(pair) if v is not None]
    state = State()
    tokens = [token_bytes(32) for _ in data]
    grants = [state.open(k,approved=True) for k in tokens]
    ordinary = [Counter() for _ in range(6)]
    bits = [0.,0.]
    wall,rebuild,errors = [],[],[]
    cold = None
    mass = visited = transitions = 0
    material = []
    for i,(src,payload) in enumerate(stream,1):
        s = payload.decode('utf8')
        delta = project(s)
        prior_mass = len(payload)+1
        require(sum(delta.values())==prior_mass,"response mass")
        expanded = expand(s)
        rate = predict([ordinary],expanded)
        direct = -sum(n*math.log2(state._prob(k)) for k,n in delta.items())
        if i==1:
            require(abs(direct/prior_mass-math.log2(257))<1e-12,"cold")
            cold = direct/prior_mass
        bits[0] += prior_mass*rate
        bits[1] += direct
        mass += prior_mass
        for a,b in zip(ordinary,expanded,strict=True):
            a.update(b)
        t = clock()
        updated = state.write(tokens[src],grants[src],state.revision(),token_bytes(32),
                              lambda:s,accepted=True)
        wall.append(clock()-t)
        transitions += len(delta)
        visited += updated
        require(len(delta)<=updated<=6*len(delta),"work")
        material.append(payload)
        if i<=128:
            t = clock()
            a = state.count[5]
            ids = np.array(sorted(a),dtype=np.int64)
            v = np.array([a[int(j)] for j in ids],dtype=np.int64)
            check = build(levels((ids,v)))
            rebuild.append(clock()-t)
            require(int(check[0].sum())==state.mass[0][0],"rebuild")
        if (i&(i-1))==0 or i in [len(data[0]),len(stream),2*min(map(len,data))]:
            errors.append(verify(state,material))
    removed = []
    for k in (drop,1-drop):
        start = clock()
        work = state.withdraw(tokens[k],grants[k],state.revision())
        removed.append(dict(owner=k,touched=work,elapsed=clock()-start))
        errors.append(verify(state,data[1-drop] if len(removed)==1 else []))
    require(len(state._events)==len(stream) and not state._sources,"markers")
    return (dict(mass=mass,answers=len(stream),transitions=transitions,touched=visited,cold=cold,
                g=bits[0]/mass,kn=bits[1]/mass,checks=len(errors),max_abs=max(errors),
                removal=[v['touched'] for v in removed]),
            dict(writes=quantiles(wall),total=sum(wall),increment128=sum(wall[:128]),
                 rebuild128=sum(rebuild),withdraw=[v['elapsed'] for v in removed]))


def run(repo):
    reference = json.loads((HERE/'profile.json').read_bytes())
    results,timing = {},{}
    for d in DOMAINS:
        _,profile = fit(repo,d)
        require(reference[d]==profile,"teacher cohort")
        data = [[s for ep in collect(repo,d,r,True).content for s in ep] for r in SOURCES[:2]]
        for idx,k in enumerate(("contiguous","alternating")):
            key = d+'_'+k
            results[key],timing[key] = replay(data,bool(idx),idx)
            print(key,file=sys.stderr,flush=True)
    return dict(results=results,wall_ns=timing)


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1])),indent=2,sort_keys=True,allow_nan=False))
