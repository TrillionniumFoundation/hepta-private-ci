"""Apply and roll back native RN64 changes on the locked 256-environment research panel."""
from collections import Counter,defaultdict
from copy import copy
from fractions import Fraction as F
from hashlib import sha256
import os
from pathlib import Path
from struct import pack,unpack

import numpy as np

from ...causal.tree import expand
from ...dominance.bounds import bounds,interval
from ...dominance.replay import models
from ...dominance.score import evaluations
from ...reproduce import read,require
from ...shared.train import parse,save
from ..events import first,scalar
from ..forest import collect
from ..inverse.lattice import inverse,word
from ..inverse.native import timed
from ..inverse.run import rows,score,endpoints
from .native import compile_kernel,calibrate,patch,negatives,invoke,STOPPER,WRITER

HERE = Path(__file__).parent


def solve(kernel,queries,prior,top):
    packets = [(pack("<dddQQ",u,b,t,int(s),15),b"\xa5"*16) for u,b,t,s in queries]
    require(all(max(abs(x),abs(b))<=2**15 and 0<=t<=1 for x,b,t,_ in queries),"numeric bounds")
    counts = Counter()
    def native():
        out = []
        for p in packets:
            code,body,answer = invoke(kernel,p)
            require(code==0 and p[0]==body,"valid immutable threshold request")
            k,n = unpack("<QQ",answer)
            require(1<=n<=64,"predicate bound")
            counts[n] += 1
            out.append(k)
        return out
    def integer():
        return [inverse(word(u),word(b),word(t),s) for u,b,t,s in queries]
    def bisect():
        return [first(0,word(2.**18),lambda k:score(q,k))[0] for q in queries]
    methods = [integer,bisect,native]
    observed = None
    clock = defaultdict(list)
    for i in range(-1,6):
        offset = i%3
        for method in methods[offset:]+methods[:offset]:
            hits,time = timed(method)
            if observed is None:
                observed = hits
            require(hits==observed,"native and host cuts")
            if i>=0:
                clock[method.__name__].append(time)
    endpoints(queries,observed)
    digest = sha256(b"".join(pack("<Q",k) for k in observed)).hexdigest()
    require(prior["inverse"]["digest"]==digest and sum(counts.values())==len(observed)*7,"cuts")
    active = {k for k in observed if k<=top}
    require(len(active)==prior["inverse"]["eligible"] and all(v%7==0 for v in counts.values()),"eligible")
    return active,dict(digest=digest,queries=len(queries),eligible=len(active),
                       predicates={str(k):v//7 for k,v in counts.items()}),clock


def write_suite(writer,bias,top,radius,cuts,previous):
    parent = pack("<4d",*bias)
    keys = sorted({0,top,top+1}|cuts|{k-1 for k in cuts})
    rolled = 0
    distinct = set()
    record = sha256()
    for k in keys:
        after = pack("<4d",*(b-scalar(k) for b in bias[:3]),bias[3])
        status,body,_,new,work,out = patch(writer,parent,after,radius)
        require(status==(0 if k<=top else 6),"radius frontier")
        record.update(body+work+out)
        if k<=top:
            require(new==after,"write")
            distinct.add(new)
            s,_,_,back,_,_ = patch(writer,new,parent,radius)
            require(s==0 and back==parent,"inverse")
            rolled += 1
        else:
            require(new==parent,"outside")
    require(record.hexdigest()==previous["distance"]["digest"],"independent distance panel")
    return dict(foreign_calls=len(keys)+rolled,records=len(keys),rollbacks=rolled,
                outside=len(keys)-rolled,distinct_models=len(distinct),digest=record.hexdigest())


def behavior(assets,actor,training,k,expected):
    ctx,_,own,_,model,_,_,impl,worlds = assets
    seen = [expand(ctx,actor,p) for p in worlds]
    actual = [row for row,n in seen]
    require(actual==expected,"actual reachable parent paths and early termination")
    digest = sha256(ctx.canonical(actual).encode()).hexdigest()
    reference = training["archive"][str(k)]
    require(digest==reference["trace"],"trained archive trace")
    rows = [evaluations(ctx,p,own,model,{0:x})[0] for p,x in zip(worlds,actual,strict=True)]
    summary = impl.w.summary
    metrics = interval(bounds(rows,summary),summary)
    require(metrics==reference["raw"],"pooled return and calls")
    return dict(environments=len(seen),visited=sum(n for x,n in seen),trace=digest,metrics=metrics)


def install(a,assets,writer,forest,radius):
    actor = assets[1]
    training = read(HERE.parent,"training.json")
    k = training["controls"]["primary"]
    check,roots,events = collect(a,assets)
    require(check==forest,"fresh event schedule")
    expected_trees = roots.copy()
    for point in sorted(events):
        if point<=k:
            for i,value in events[point]:
                expected_trees[i] = value
    # An independent in-memory state with no file writeback.
    twin = copy(actor)
    twin.network = dict(actor.network)
    bias = actor.network["b2"]
    parent = bias.astype("<f8").tobytes()
    candidate = pack("<4d",*(float(b)-scalar(k) for b in bias[:3]),float(bias[3]))
    require(k>0 and candidate!=parent and len(parent)==32,"trained nonidentity")
    test = negatives(writer,parent,candidate,radius)
    status,_,_,changed,_,_ = patch(writer,parent,candidate,radius)
    require(status==0 and candidate==changed,"selected threshold")
    twin.network["b2"] = np.frombuffer(changed,dtype="<f8").copy()
    edited = behavior(assets,twin,training,k,expected_trees)
    code,_,_,back,_,_ = patch(writer,changed,parent,radius)
    require(code==0 and back==parent==bias.astype("<f8").tobytes(),"rollback")
    twin.network["b2"] = np.frombuffer(back,dtype="<f8").copy()
    restored = behavior(assets,twin,training,0,roots)
    return dict(t=k,negative_cases=test,edited=edited,restored=restored,
                different=sum(a!=b for a,b in zip(roots,expected_trees,strict=True)),
                changed_words=sum(parent[i:i+8]!=changed[i:i+8] for i in range(0,32,8)),
                restored_bytes=len(back))


def experiment(a):
    from hepta.hia_agent_contract import installation_manifest
    source = Path(os.environ["M22"])
    prior = read(HERE.parent/"inverse","results.json")
    forest = read(HERE.parent,"forest.json")
    times = {}
    (kernel,stop),times["compile_stop"] = timed(lambda:compile_kernel(source,STOPPER))
    (writer,write),times["compile_patch"] = timed(lambda:compile_kernel(source,WRITER))
    tests = calibrate(source,kernel)
    with models(a) as (assets,_):
        (queries,bias,captured),times["capture"] = timed(lambda:rows(assets,forest))
        require(captured==prior["captured"],"fixed panel")
        cuts,probe,times["timings"] = solve(kernel,queries,prior,forest["top"])
        original = tuple(map(float,assets[1].network["b2"]))
        require(original[:3]==bias,"model identity")
        radius = float(F(forest["radius"]))
        require(F(radius)==F(forest["radius"]),"exact radius")
        panel,times["writes"] = timed(lambda:write_suite(writer,original,forest["top"],radius,cuts,prior))
        trial,times["behavior"] = timed(lambda:install(a,assets,writer,forest,radius))
    times["installation"] = installation_manifest()
    return dict(kernel=stop,writer=write,threshold=probe,patch=panel,trial=trial,artificial=tests,
                adoptions=0,main_cloud_rows=0,test_queries=0,backwards=0),times


if __name__=="__main__":
    a = parse()
    result,clocks = experiment(a)
    save(a.out,"results.json",result)
    save(a.out,"time.json",clocks)
    print(result["trial"]["different"],result["patch"]["rollbacks"])
