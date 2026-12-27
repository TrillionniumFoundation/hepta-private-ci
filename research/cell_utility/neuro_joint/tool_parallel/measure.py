"""GPT and Claude held tasks. No utterance or per-task output is written."""
from hashlib import sha256
import json
from pathlib import Path
import resource
import sys

import numpy as np
from threadpoolctl import threadpool_limits

from prefix import DOMAINS,read,task_root,split
from transfer_domain.visibility import agent_view
from transfer_domain.freeze import TEACHERS
from ..amplitude.signals import check
from ..tool_choices import fit,records,score
from . import slots

HERE=Path(__file__).parent
REFERENCE=("hepta","pair_pos","ema_pos")


def held(folder,domain,teacher):
    ids,episodes=read(folder,domain,teacher)
    allowed=set(split(ids)[1])
    selected=[ep for ep in episodes if task_root(domain,ep["task_id"]) in allowed]
    packets,structure,labels,owners,tasks,attempts,good,complete=[],[],[],[],[],[],[],[]
    empty=missed=0
    for ep in agent_view(selected):
        packet,coarse,actions,lost=records.aligned(domain,teacher,ep)
        missed+=lost
        if not actions:
            empty+=1
            continue
        k=task_root(domain,ep["task_id"])
        owners.append(k)
        tasks.extend([k]*len(actions))
        structure.extend(coarse)
        attempts.extend([len(packets)]*len(actions))
        packets.append(packet)
        labels.extend(actions)
        good.append(ep["reward_info"]["reward"]==1)
        complete.append(lost==0)
    check(len(packets)+empty==len(allowed)*4 and len(tasks)==len(labels))
    return records.Archive(packets,np.asarray(structure,dtype=float),labels,np.array(owners),
                           np.array(tasks),np.array(attempts),np.array(good),np.array(complete),missed,empty)


def support(labels,options,cap):
    multiple=np.array([len(t)>1 for t in labels])
    same=np.array([len(t)>1 and len(set(t))==1 for t in labels])
    unknown=np.array([t not in options for t in labels])
    return multiple,same,unknown,dict(repeated=int(same.sum()),unseen=int(unknown.sum()),
                      over_cap=sum(len(t)>cap for t in labels),lengths=np.bincount(list(map(len,labels))).tolist())


def summary(data,output,features):
    multiple,same,unknown,_=features
    other,_=score.outcomes(data,output)
    yes=np.array([p is not None and len(p)>1 for p in output])
    match=np.array([p==q for p,q in zip(output,data.labels,strict=True)])
    permutation=np.array([p is not None and sorted(p)==sorted(q) for p,q in zip(output,data.labels,strict=True)])
    first=np.array([p is not None and p[:1]==q[:1] for p,q in zip(output,data.labels,strict=True)])
    count=lambda arr:int(np.sum(arr))
    report={k:other[k] for k in ("exact","macro","calls","trials","tasks","ties","parallel")}
    report.update(declared=count(yes),detected=count(yes&multiple),false=count(yes&~multiple),
                  first_only=count(first&multiple&~match),unordered=count(permutation&multiple),
                  repeated=count(same&match),unseen=count(match&unknown))
    check(report["parallel"]<=report["unordered"]<=report["detected"]<=report["declared"])
    check(report["parallel"]==count(match&multiple))
    return report,np.column_stack((match,match&multiple,yes&~multiple))


def fold(task,par,values):
    keys,inv,sizes=np.unique(task,return_inverse=True,return_counts=True)
    totals=np.bincount(inv,weights=par)
    draws=np.random.default_rng(24122617).integers(0,len(keys),size=(4000,len(keys)))
    support=totals[draws].sum(axis=1)
    good=support>0
    baseline=values["hepta_pos"]
    metrics={k:dict(macro=float(np.mean(np.bincount(inv,weights=v[:,0])/sizes)),
                    parallel=int(v[:,1].sum()),false=int(v[:,2].sum())) for k,v in values.items()}
    tests={}
    ci=lambda v:np.quantile(v,[.025,.975]).tolist() if len(v) else None
    for name in REFERENCE:
        diff=baseline.astype(int)-values[name].astype(int)
        score_diff=np.bincount(inv,weights=diff[:,0])/sizes
        numerator=np.bincount(inv,weights=diff[:,1])[draws].sum(axis=1)
        err=np.bincount(inv,weights=diff[:,2])[draws].sum(axis=1)
        net=int(diff[:,1].sum())
        false=int(diff[:,2].sum())
        gain=float(metrics["hepta_pos"]["macro"]-metrics[name]["macro"])
        tests[name]=dict(macro=gain,macro_ci=ci(score_diff[draws].mean(axis=1)),parallel=net,
                         parallel_rate=net/int(totals.sum()) if totals.sum() else None,
                         parallel_ci=ci(numerator[good]/support[good]),false=false,false_ci=ci(err),
                         improves=net>0 and false<=0 and gain>=0)
    return dict(tasks=len(keys),support=int(totals.sum()),tasks_with_parallel=int((totals>0).sum()),
                empty_bootstrap=int((~good).sum()),tests=tests,metrics=metrics,passes=tests["hepta"]["improves"])


def domain_run(folder,domain,binary,old,new):
    train,graph,options,models,lock=fit.train(folder,binary,domain)
    for key in ("archive","choices","directory","graph","models"):
        check(lock[key]==old[key])
    positions,stamp=slots.train(folder,binary,domain,old)
    check(stamp["label_counts"]==new["label_counts"])
    for key in slots.HEADS:
        check(stamp["models"][key]["weights"]==new["models"][key]["weights"])
    panels={}
    tasks=[]
    parallel=[]
    combined={}
    for teacher in TEACHERS:
        data=held(folder,domain,teacher)
        check(not set(train.tasks)&set(data.tasks))
        view,config=records.channels(binary,data,graph)
        check(config["config"]==old["states"]["config"])
        parts=support(data.labels,options,len(new["label_counts"])-1)
        tasks.extend(data.tasks)
        parallel.extend(parts[0])
        guesses={k:score.choice(fit.scores(view,k,p),options) for k,p in models.items()}
        for key,model in positions.items():
            z=fit.design(view,key)
            guesses[key+"_pos"]=slots.predict(z,model)
            guesses[key+"_known"]=slots.predict(z,model,data.labels)
        reports={}
        for name,output in guesses.items():
            report,values=summary(data,output,parts)
            reports[name]=report
            combined.setdefault(name,[]).append(values)
        panels[teacher]=dict(archive=data.metadata(),support=parts[-1],results=reports)
    pooled=fold(np.asarray(tasks),np.asarray(parallel),{k:np.vstack(v) for k,v in combined.items()})
    return dict(panels=panels,paired=pooled)


def run(folder,binaries):
    start=fit.mark()
    binary=binaries/"adaptive"
    locked=slots.lockfile(binary)
    positions=json.loads((HERE/"lock.json").read_bytes())
    for key,h in positions["sources"].items():
        check(sha256((HERE/key).read_bytes()).hexdigest()==h)
    trials={}
    for domain in DOMAINS:
        print("comparing",domain,file=sys.stderr,flush=True)
        trials[domain]=domain_run(folder,domain,binary,locked["domains"][domain],positions["trials"][domain])
    return dict(domains=trials,passes=all(r["paired"]["passes"] for r in trials.values()),
                elapsed=fit.duration(start),peak_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                child_kib=resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss,
                sources={k:sha256((HERE/k).read_bytes()).hexdigest() for k in
                         ("measure.py","lock.json","../tool_choices/score.py")})


if __name__=="__main__":
    with threadpool_limits(limits=1):
        print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,allow_nan=False))
