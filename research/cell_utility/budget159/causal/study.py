"""Evaluate only after all causal policy tables are fixed."""
import argparse
from collections import Counter
from fractions import Fraction as F
from hashlib import sha256
from itertools import product
import gzip
import json
from pathlib import Path
import time

from .tree import END, compile_e6, execute
from ..measure import bootstrap, passes, LAWS
from ..shrink import compile_actions, structure
from ..reproduce import validate, require, read, REV

HERE = Path(__file__).parent
ARMS = ("e6","cut","rescheduled")


def construct(ctx,actor,publics,clock):
    records, counts = [],Counter()
    identity = sha256()
    def timed(label,f,*args):
        before = time.process_time_ns()
        item = f(*args)
        clock[label] += time.process_time_ns()-before
        return item
    for j,public in enumerate(publics):
        a,b,c,stats = timed("compile",compile_e6,ctx,actor,public)
        counts.update(stats)
        records.append((a,b,c))
        identity.update(ctx.canonical([a,b,c]).encode())
        for k,word in enumerate(product(range(3),repeat=3)):
            tasks = [("raw",None),("base",b),("plan",c)]
            rot = (j+k)%3
            got = {name:timed("execute_"+name,execute,ctx,actor,public,word,t)
                   for name,t in tasks[rot:]+tasks[:rot]}
            require(got["base"]==got["plan"] and got["base"][0]==got["raw"][0]
                    and got["base"][1]<=got["raw"][1],"executed decisions")
            counts["test_streams"] += 1
            counts["raw_stream_actor_rows"] += got["raw"][1]
    return records,dict(counts),identity.hexdigest()


def replay_tree(w,world,tree,law,posterior,reference=None):
    """Evaluate variable-memory policy on original fee nodes, keeping exact structural path proofs."""
    aug = world["augmented"]
    edges = w.risk.rebind(law,aug["keys"],aug["index"])
    traces,costs = {},{}
    pay = Counter()
    calls=fees=complete=F(0)
    def walk(j,node,depth,key,probabilities):
        nonlocal calls,fees,complete
        state,fee = aug["keys"][j]
        a,children = node
        require(law["masks"][state][a] and depth==world["states"][state]["tick"],"physical action")
        if reference is not None:
            require(a==reference[j],"full graph and compiled decisions differ")
        if a not in END:
            row = edges[j][a]
            require(len(row)==len(children),"branch set")
            for i,((p,child,_),sub) in enumerate(zip(row,children,strict=True)):
                history = key+((depth+1,i),) if len(row)==3 else key
                walk(child,sub,depth+1,history,probabilities+(p,))
            return
        require(key not in traces and not children,"duplicate leaf")
        p = posterior[state]
        mass = F(1)
        for q in probabilities:
            mass *= q
        traces[key] = (depth,a,p,probabilities)
        costs[key] = fee
        calls += (depth+1)*mass
        fees += fee*mass
        if a==0:
            pay[-fee] += mass
        else:
            right = p if a==5 else 1-p
            pay[1-fee] += right*mass
            pay[-1-fee] += (1-right)*mass
            complete += mass
    walk(0,tree,0,(),())
    require(sum(pay.values())==1,"mass")
    pmf = dict(payoff={k:v for k,v in pay.items() if v},calls=calls,fees=fees,completion=complete,
               mean=sum((k*v for k,v in pay.items()),F(0)))
    return pmf,traces,costs


def check(w,world,plans,law,posterior,option):
    raw = w.actions(world,None,"e6")
    base,_,_ = compile_actions(raw,*structure(world,raw))
    rows,records,fees = [],[],[]
    for plan,ref in zip(plans,(raw,base,None),strict=True):
        pmf,hist,cost = replay_tree(w,world,plan,law,posterior,ref)
        if ref is not None:
            require(pmf==w.evaluate(world,ref,option),"original evaluation")
        rows.append(pmf)
        records.append(hist)
        fees.append(cost)
    require(records[1]==records[2],"timing, posterior, probabilities or terminal changed")
    require(all(fees[2][k]<=v for k,v in fees[1].items()),"paid fee increased")
    require(rows[1]["calls"]==rows[2]["calls"],"calls changed")
    require(rows[2]["mean"]-rows[1]["mean"]==rows[1]["fees"]-rows[2]["fees"],"fee accounting")
    return rows


def prior_keys(impl,src,v2):
    rows = []
    for directory in (src,v2):
        for s in ("TRAIN","SELECTION","TEST"):
            path = directory/"results"/(s+"_PUBLICS.json")
            if directory==v2:
                pins = read(HERE.parents[1]/"recheck","v2_snapshot.json")["changed"]
                pin = pins["research/wsp_continuation_20261225_e044/ls159_v2/results/"+path.name]
                require(sha256(path.read_bytes()).hexdigest()==pin["sha256"],"v2 file")
            rows += json.loads(path.read_bytes())
    for folder in [HERE.parent,HERE.parent/"pricing"]:
        rows += impl.w.sample(int((folder/"seed.txt").read_text(),16),64,"prior")
    return rows

def study(src,v2,checkpoint,seed):
    p,impl = validate(src)
    w = impl.w
    raw = checkpoint.read_bytes()
    require(impl.pin(raw)==p["checkpoint"],"wrong checkpoint")
    model = json.loads(gzip.decompress(raw))
    extra = model.pop("nominal_raw")
    ctx,actor,own,enum = impl.context.load_model_context(model)
    public = w.sample(seed,128,"reachable")
    def keys(items):
        return {impl.context.canonical({k:v for k,v in item.items() if k!="id"}) for item in items}
    old = prior_keys(impl,src,v2)
    clock = Counter()
    plans,stats,identity = construct(ctx,actor,public,clock)
    independent = impl.context.load_independent(extra,model["n_grid"])
    counts = Counter()
    outcomes = {law:{key:[] for key in ARMS} for law in LAWS}
    for i,(row,trees) in enumerate(zip(public,plans,strict=True)):
        start = time.process_time_ns()
        world = w.prepare(ctx,actor,own,enum,row,model,F(1),counts,teacher=False)
        clock["full_graph"] += time.process_time_ns()-start
        start = time.process_time_ns()
        _,law,post,_ = w.graph(ctx,actor,independent,enum,row,model,world["states"])
        for name,option in zip(LAWS,(None,(law,post)),strict=True):
            args = option or (world["law"],world["posterior"])
            results = check(w,world,trees,*args,option)
            for label,pmf in zip(ARMS,results,strict=True):
                outcomes[name][label].append(pmf)
        clock["verification"] += time.process_time_ns()-start
        if i%16==15:
            print("verified",i+1,flush=True)
    report = {}
    for law,d in outcomes.items():
        values = {k:w.pool(v,F(1)) for k,v in d.items()}
        a,b = values["cut"],values["rescheduled"]
        gains = [new["mean"]-old["mean"] for old,new in zip(d["cut"],d["rescheduled"],strict=True)]
        require(min(gains)>=0,"mean loss")
        gates = passes(b,a)
        gates["calls"] = b["calls"]==a["calls"]
        report[law] = dict(point={k:{label:float(x) for label,x in m.items()} for k,m in values.items()},
                           gates=gates,worlds_cheaper=sum(x>0 for x in gains),
                           change={k:w.summary.scalar(b[k]-a[k]) for k in ("mean","calls","pooled_CVaR95","J")},
                           intervals=bootstrap(d["cut"],d["rescheduled"]))
    ratio = stats["encoder_rows"]/counts["original_encoder_forward_rows"]
    passed = ratio<.1 and all(all(r["gates"].values()) for r in report.values())
    saved = clock["execute_raw"]-clock["execute_plan"]
    cpu = dict(process_ns=dict(clock),streams_per_world=27,
               breakeven_reuses=None if saved<=0 else 27*clock["compile"]/saved)
    code = {name:sha256((HERE/name).read_bytes()).hexdigest() for name in
            ("tree.py","study.py","PLAN.md","../shrink.py","../measure.py","../reproduce.py")}
    return dict(revision=REV,seed_hex=f"{seed:032x}",code=code,identity=identity,compiled=stats,
                reference=dict(counts),panels=report,ratio=ratio,passed=passed,
                unique=len(keys(public)),prior=len(old),overlap=len(keys(public)&keys(old)),
                real_users=0,adoptions=0),cpu


if __name__=="__main__":
    cli = argparse.ArgumentParser()
    for field in ("src","v2","checkpoint","out"):
        cli.add_argument(field,type=Path)
    args = cli.parse_args()
    args.out.mkdir(exist_ok=False)
    seed = bytes.fromhex((HERE/"seed.txt").read_text().strip())
    require(len(seed)==16,"seed")
    result,cpu = study(args.src.resolve(),args.v2.resolve(),args.checkpoint,int.from_bytes(seed,"big"))
    for name,row in (("results",result),("timing",cpu)):
        (args.out/(name+".json")).write_text(json.dumps(row,sort_keys=True,indent=2,allow_nan=False)+"\n")
