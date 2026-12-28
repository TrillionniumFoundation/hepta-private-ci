"""Read both trained workers, train the merged reference, compare output and weight mixing."""
from collections import Counter
import json
from math import fsum
from pathlib import Path
from struct import unpack
import sys

from block_calibration import half,project
from block_sources import trajectory
from block_trial import backoff,evaluate,language_task
from context_checks import Full
from context_reference import scores
from context_histogram import Histogram,NativeHistogram,pack_counts
from histogram_link import source,partition
from histogram_run import train
from histogram_worker import IMAGE,SEEDS,SIZE,SOURCES,canonical,model,sha
from massive_panel import body,require


def readback(reports,scope):
    a,b=reports
    for node,doc in enumerate(reports):
        require(doc["image"]==IMAGE and doc["source"]==SOURCES[node] and
                doc["node"]==node and doc["first"]["node"]==node,"worker")
        require(doc["first"]["scope"]==scope and doc["first"]["seed"]==8
                and doc["first"]["epoch"]==1,"task")
        require([r["seed"] for r in doc["records"]]==list(SEEDS),"seed")
        require(all(len(r["steps"])==8 and all(k["ns"]>0 and len(k["state"])==64
                for k in r["steps"]) for r in doc["records"]),"steps")
        require(doc["records"][0]["steps"][0]["state"]==doc["first"]["state"],"initial")
        require(doc["wall_ns"]>=sum(z["ns"] for r in doc["records"] for z in r["steps"])>0,"time")
    require(a["first"]["parent"] is None and b["first"]["parent"]==sha(canonical(a["first"])),"order")
    ack=a["feedback"]
    require(isinstance(ack,dict) and b["feedback"] is None and ack["peer"]==b["first"] and ack["seed"] in SEEDS
            and 1<=ack["epoch"]<=8 and (ack["seed"],ack["epoch"])<(31,8),"overlap")


def states(doc,path):
    raw=Path(path).read_bytes()
    require(len(raw)==SIZE*len(SEEDS) and sha(raw)==doc["weights"],"file")
    result={}
    for i,row in enumerate(doc["records"]):
        v=raw[i*SIZE:(i+1)*SIZE]
        require(sha(v)==row["steps"][-1]["state"],"trained state")
        result[row["seed"]]=unpack("<672d",v)
    return result


def measure(task,dist):
    best={p:max(range(28),key=z.__getitem__) for p,z in dist.items()}
    result={}
    for name,(obs,traces) in task.tests.items():
        loss=fsum(n*half(dist[a,b],y) for (a,b,y),n in Counter(obs).items())/len(obs)
        hits=sum(best[a,b]==y for a,b,y in obs)
        same=[sum(k==j for k,j in zip(trajectory(best,start,len(gold)),gold,strict=True))
              for start,gold in traces]
        result[name]=dict(loss=loss,hits=hits,exact=same.count(5),symbols=sum(same))
    return result


def blend(p,q,weight):
    return [(1.-weight)*x+weight*y for x,y in zip(p,q,strict=True)]


def assess(task,first,second,combined,support,decoder):
    def grid(w):
        return {(a,b):project(scores(w,28,8,a,b)) for a in range(28) for b in range(28)}
    a,b=grid(first),grid(second)
    avg=grid(blend(first,second,.5))
    joint=grid(combined)
    pool={p:blend(a[p],b[p],.5) for p in a}
    routed={p:blend(a[p],b[p],(support[1][p]+1)/(support[0][p]+support[1][p]+2)) for p in a}
    count=backoff(task)
    local={p:count(*p) for p in a}
    menu=dict(a=a,b=b,weights=avg,joint=joint,pool=pool,routed=routed,backoff=local)
    result={name:measure(task,t) for name,t in menu.items()}
    for name,w in (("a",first),("b",second),("joint",combined)):
        ref=evaluate(task,w,decoder)["test"]
        for lang,x in ref.items():
            require(all(x[k]==result[name][lang][k] for k in ("hits","exact","symbols")),"cold")
    for lang,(obs,traces) in task.tests.items():
        q=fsum(n*fsum((u-v)**2 for u,v in zip(a[p],b[p],strict=True))
               for p,n in Counter((i,j) for i,j,k in obs).items())/(8*len(obs))
        diff=(result["a"][lang]["loss"]+result["b"][lang]["loss"])/2-result["pool"][lang]["loss"]
        require(abs(q-diff)<1.e-12,"mean discrepancy")
    return result


def run(src,hist,decoder):
    plan,pieces=partition(src,96,2)
    logs=[json.loads(Path(f"worker{j}.json").read_bytes()) for j in (0,1)]
    readback(logs,plan.scope)
    sets=[states(z,f"model{j}.bin") for j,z in enumerate(logs)]
    support=[Counter((a,b) for a,b,t in rows) for rows in pieces]
    results=[]
    for i in SEEDS:
        task=language_task(i,96,src)
        require(task.w==unpack("<672d",model(i)),"start")
        rows=pack_counts(28,task.lessons)
        history=train(task,rows,Histogram,hist)
        # Replay each remote seed once locally against the other implementation.
        trials=[]
        for j,part in enumerate(pieces):
            reference=train(task,pack_counts(28,part),Histogram,hist)
            require([x[1] for x in reference]==[v["state"] for v in
                    logs[j]["records"][i-SEEDS.start]["steps"]],"remote trace")
            trials.append(reference[-1][2])
        w,state,ns=history[-1]
        scores=assess(task,sets[0][i],sets[1][i],w,support,decoder)
        result=dict(seed=i,merged=state,ns=ns,replays_ns=trials,quality=scores)
        with Path(f"round{i}.json").open("xb") as f:
            f.write(body(result)+b"\n")
        results.append(result)
        print(i,state,flush=True)
    with Path("histogram_mix.json").open("xb") as f:
        f.write(body(results)+b"\n")


if __name__=="__main__":
    run(source(sys.argv[1]),NativeHistogram(sys.argv[2]),Full(sys.argv[3]))
