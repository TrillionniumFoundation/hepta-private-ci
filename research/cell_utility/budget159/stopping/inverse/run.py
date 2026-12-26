"""Calibrate the machine-level inverse on reachable E6 rows and real edit distances."""
from collections import Counter,defaultdict
from fractions import Fraction as F
from hashlib import sha256
import os
from pathlib import Path
from struct import pack
import sys

import numpy as np
from ...causal.tree import END,observe
from ...dominance.replay import models
from ...reproduce import read,require,module
from ...shared.train import parse,save
from ..events import winner_gap,Node,first,tree,scalar
from .lattice import inverse,word
from .native import setup,prepare,result,timed,expected

HERE = Path(__file__).parent
PINS = dict(threshold="dcc684daa6b4b9198759cc0eb609fc3d20eca6895600128a32a58a093222ec01",
            rn64_reference="34a6c733b746ba05168a89f25773230385d4aa899947ba15a9d61d61ed9563be")


def upstream():
    folder = Path(os.environ["INV_SOURCE"])
    for name,pin in PINS.items():
        require(sha256((folder/(name+".py")).read_bytes()).hexdigest()==pin,name)
    old = sys.modules.get("rn64_reference")
    try:
        sys.modules["rn64_reference"] = module(folder/"rn64_reference.py","rn64_reference")
        return module(folder/"threshold.py","threshold").single_threshold
    finally:
        if old is None:
            sys.modules.pop("rn64_reference",None)
        else:
            sys.modules["rn64_reference"] = old


def rows(assets,forest):
    ctx,actor,_,_,_,_,_,_,worlds = assets
    model = actor.network
    b = model["b2"][:3]
    top = forest["top"]
    capture = sha256()
    queries = []
    roots = []
    updates = defaultdict(list)
    total = Counter()
    def visit(s):
        mass,bank,public = actor.represent(p,s)
        x = np.tanh(model["w1"]@np.r_[public,mass,bank]+model["b1"])
        u = model["w2"]@x
        z = u+model["b2"]
        belief = actor.sigmoid(z[3])
        y = np.array([0.,*z[:3],1-2*belief,2*belief-1])
        flags = ctx.legal(p,s)
        capture.update(u.astype("<f8").tobytes()+y.tobytes()+bytes(map(int,flags)))
        allowed = [i for i in range(6) if flags[i]]
        a = max(allowed,key=y.__getitem__)
        total["nodes"] += 1
        if a in END:
            return Node(a,a,0,())
        winner_gap(b,u[:3],a-1,[i-1 for i in allowed if i not in END])
        stops = [i for i in allowed if i in END]
        cut = top+1
        end = -1
        if stops:
            end = max(stops,key=y.__getitem__)
            q = float(u[a-1]),float(b[a-1]),float(y[end]),end>a
            require(0<=q[2]<=1,"terminal scope")
            queries.append(q)
            k = inverse(*map(word,q[:3]),q[3])
            if k<=top:
                cut = k
                cuts.add(k)
        else:
            total["no_terminal"] += 1
        return Node(a,end,cut,tuple(visit(c) for c in observe(ctx,p,s,a)[1]))
    for index,p in enumerate(worlds):
        cuts = set()
        root = visit(ctx.initial(p))
        z = tree(root,0)
        roots.append(z)
        for k in sorted(cuts):
            new = tree(root,k)
            if z!=new:
                z = new
                updates[k].append((index,new))
    digest = sha256(ctx.canonical([roots,sorted(updates.items())]).encode()).hexdigest()
    require(digest==forest["trees"] and capture.hexdigest()==forest["words"],"complete forest")
    total.update(effective=len(updates),compared=len(queries))
    return queries,tuple(map(float,b)),dict(counts=total,trees=digest,words=capture.hexdigest())


def score(q,k):
    a,b,t,s = q
    z = a+(b-scalar(k))
    return z<t if s else z<=t


def endpoints(queries,hits):
    require(all(k>0 and score(q,k) and not score(q,k-1)
                for q,k in zip(queries,hits,strict=True)),"neighbor words")
    return hits


def compare(queries,top,ref):
    def bisect():
        return [first(0,word(2.**18),lambda k:score(q,k))[0] for q in queries]
    def shift():
        return endpoints(queries,[inverse(word(a),word(b),word(t),s) for a,b,t,s in queries])
    def original():
        return [ref(word(a),word(b),word(t),s,15)["threshold_word"] for a,b,t,s in queries]
    methods = dict(shift=shift,reference=original,bisect=bisect)
    hits = None
    clock = defaultdict(list)
    for j in range(-1,5):
        keys = list(methods)
        for key in keys[j:]+keys[:j]:
            out,times = timed(methods[key])
            if hits is None:
                hits = endpoints(queries,out)
            require(out==hits,"threshold mismatch")
            if j>=0:
                clock[key].append(times)
    diagnostic = Counter()
    for q,k in zip(queries,hits,strict=True):
        a,b,t,s = q
        exact = F(a)+F(b)-F(t)
        guess = max(float(exact),0.)
        if F(guess)<exact or (s and F(guess)==exact):
            guess = scalar(word(guess)+1)
        err = word(guess)-k
        diagnostic["strict" if s else "inclusive"] += 1
        diagnostic["early" if err<0 else "late" if err>0 else "equal"] += 1
        diagnostic["max_steps"] = max(diagnostic["max_steps"],abs(err))
    selected = {k for k in hits if k<=top}
    ordered = sha256(b"".join(pack("<Q",k) for k in hits)).hexdigest()
    return selected,dict(digest=ordered,eligible=len(selected),single_round=diagnostic),clock


def compare_distance(kernel,bias,forest,cuts):
    top = forest["top"]
    keys = sorted({0,top,top+1}|cuts|{k-1 for k in cuts})
    r = F(forest["radius"])
    require(F(float(r))==r,"exact radius")
    packets = []
    different = 0
    for k in keys:
        t = scalar(k)
        body = [v for b in bias for v in (b,b-t)]
        different += int(sum((F(b-t)-F(b))**2 for b in bias)!=3*F(t)**2)
        packets.append(pack("<7d",*body,float(r)))
    def host():
        return [expected(p) for p in packets]
    def native():
        return [result(kernel,prepare(p)) for p in packets]
    def batched():
        return [result(kernel,j) for j in prepared]
    observed = None
    clock = defaultdict(list)
    for j in range(-1,5):
        prepared,ts = timed(lambda:[prepare(p) for p in packets])
        if j>=0:
            clock["prepare"].append(ts)
        methods = [host,native,batched]
        for fn in methods[j:]+methods[:j]:
            answers,ts = timed(fn)
            if observed is None:
                observed = answers
            require(observed==answers,"full bias work area")
            if j>=0:
                clock[fn.__name__].append(ts)
    h = sha256()
    for k,(status,body,work,output) in zip(keys,observed,strict=True):
        require(status==0 and output==pack("<Q",int(k<=top)),"real boundary")
        h.update(body+work+output)
    return dict(records=len(keys),native_evaluations=12*len(keys),different=different,
                digest=h.hexdigest(),outside=1,compared_workspace_bytes=len(keys)*3168),clock


if __name__=="__main__":
    a = parse()
    kernel,source,build = setup()
    ref = upstream()
    forest = read(HERE.parent,"forest.json")
    with models(a) as (assets,_):
        (queries,bias,captured),t0 = timed(lambda:rows(assets,forest))
    selected,summary,t1 = compare(queries,forest["top"],ref)
    require(len(selected)==forest["knots"],"knots")
    d,t2 = compare_distance(kernel,bias,forest,selected)
    result_data = dict(captured=captured,inverse=summary,distance=d,adoptions=0)
    save(a.out,"results.json",result_data)
    save(a.out,"time.json",dict(installation=source,build=build,capture=t0,inverse=t1,distance=t2))
    print(result_data,flush=True)
