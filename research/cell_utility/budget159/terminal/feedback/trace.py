"""Causal per-trial simulator with binary outcome, no oracle probability in learner inputs."""
from collections import Counter
from fractions import Fraction as F
from hashlib import sha256
import json
import math
from pathlib import Path
import sys
from time import perf_counter_ns
import numpy as np
from ..study import frozen, read
from .solver import check

HERE = Path(__file__).resolve().parent
SIZES = (64,256,2048)
NODES = 8


def derive(seed,label):
    check(len(seed)==64 and seed==bytes.fromhex(seed).hex() and isinstance(label,str))
    return int.from_bytes(sha256(bytes.fromhex(seed)+b"/"+label.encode()).digest()[:16],"big")


def key(pub):
    data = {k:v for k,v in pub.items() if k!="id"}
    return sha256(json.dumps(data,sort_keys=True).encode()).hexdigest()


def extra(pub,s):
    result = []
    h = s["history"]
    check(all(1<=r["observation_tick"]<=s["tick"] for r in h))
    for rate in (.5,2.,8.):
        weights = [math.exp(-rate*sum(pub["duration"][i:])) for i in range(7)]
        flow = [(b-a)*v for a,b,v in zip(weights[:-1],weights[1:],pub["drive"],strict=True)]
        evidence = [(2*r["observation"]-1)*(2*r["reliability"]-1)*weights[r["observation_tick"]] for r in h]
        result.extend((sum(flow),sum(evidence),sum(abs(x) for x in evidence),
                       sum(flow[s["tick"]:])))
    return result


def act(actor,ctx,pub,state):
    mass,bank,public = actor.represent(pub,state)
    net = actor.network
    hidden = np.tanh(net["w1"]@np.r_[public,mass,bank]+net["b1"])
    out = net["w2"]@hidden+net["b2"]
    p = float(actor.sigmoid(out[3]))
    q = [0.,*out[:3],1-2*p,2*p-1]
    choice = int(np.argmax(np.where(ctx.legal(pub,state),q,-np.inf)))
    return choice,np.r_[hidden,1.],float(out[3]),q


def outcome(old,success):
    check(old in (4,5) and type(success) is bool)
    return float((old==5)==success)


def sample_edge(weights,rng):
    check(all(w>=0 for w in weights) and sum(weights)>0)
    u = F(float(rng.random()))*sum(weights)
    for i,w in enumerate(weights):
        u -= w
        if u<0:
            return i
    raise ArithmeticError("unnormalized outcome")


def episode(ctx,actor,independent,pub,rng,count,clock,verify=False):
    state = ctx.initial(pub)
    oracle = ctx.Oracle(pub,independent,actor.confusion)
    while True:
        t = perf_counter_ns()
        choice,x,z,q = act(actor,ctx,pub,state)
        clock["representation"] += perf_counter_ns()-t
        count["actions"] += 1
        if verify:
            check(q==actor.predict(pub,state)["q"])
            count["original_checks"] += 1
        if choice in (0,4,5):
            # Record a STOP but do not assign any label if one is ever encountered.
            if choice==0:
                count["stopped"] += 1
                return None
            t = perf_counter_ns()
            row = np.r_[x,extra(pub,state)]
            clock["extra"] += perf_counter_ns()-t
            # This probability stays entirely inside the synthetic environment.
            target = int(F(float(rng.random()))<F(oracle.posterior(state)))
            success = int(choice-4)==target
            count["success"] += int(success)
            count["submitted"] += 1
            return row,z,outcome(choice,success)
        due = ctx.due_request(pub,state,choice)
        event = None
        if due is not None:
            predictive = oracle.belief(state)@oracle.transitions[state["tick"]]@oracle.emissions[due-1]
            fail = pub["failure_probability"]
            weights = [F(float(fail)),*(F(float((1-fail)*p)) for p in predictive)]
            check(abs(float(sum(weights))-1)<1.e-11)
            j = sample_edge(weights,rng)
            event = dict(observation_tick=due)
            if j:
                event["observation"] = j-1
                count["observed"] += 1
            else:
                event["failure"] = True
                count["failures"] += 1
        state = ctx.successor(pub,state,choice,event)


def seed_at(path):
    data = path.read_text()
    check(len(data)==65 and data[-1]=="\n")
    derive(data[:-1],"check")
    return data[:-1]


def fingerprint(x):
    return sha256(np.asarray(x,dtype="<f8").tobytes()).hexdigest()


def create(src,model_path,output,j,seed):
    check(type(j) is int and 0<=j<NODES)
    start = perf_counter_ns()
    impl,model,assets,independent = frozen(src,model_path,True)
    ctx,actor,_,_ = assets
    tag = "node-"+str(j)
    public = impl.w.sample(derive(seed,tag),SIZES[-1],tag)
    rng = np.random.default_rng(derive(seed,tag+"-outcomes"))
    counts,clock,rows = Counter(),Counter(),[]
    for i,pub in enumerate(public):
        row = episode(ctx,actor,independent,pub,rng,counts,clock,i%128==0)
        if row is not None:
            rows.append(row)
    check(counts["stopped"]==0 and len(rows)==SIZES[-1],"STOP in feedback population")
    x,z,y = map(np.asarray,zip(*rows,strict=True))
    check(x.shape==(len(rows),61))
    clock["wall"] = perf_counter_ns()-start
    with (output/(tag+".npz")).open("xb") as f:
        np.savez(f,x=x,z=z,y=y)
    info = dict(node=j,counts=dict(counts),keys=digest_keys(public),
                data=[fingerprint(a) for a in (x,z,y)])
    dump(output/(tag+".json"),info)
    dump(output/(tag+".times.json"),dict(clock))


def digest_keys(public):
    return sha256("".join(map(key,public)).encode()).hexdigest()


def dump(path,obj):
    with path.open("x") as f:
        print(json.dumps(obj,indent=2,sort_keys=True,allow_nan=False),file=f)


if __name__=="__main__":
    source,checkpoint,folder,node = sys.argv[1:]
    create(Path(source),Path(checkpoint),Path(folder),int(node),seed_at(HERE/"train.txt"))
