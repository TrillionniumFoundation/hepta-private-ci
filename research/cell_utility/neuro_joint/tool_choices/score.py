"""Frozen held-out action evaluation with ties and unseen ordered tuples kept as errors."""
from hashlib import sha256
import json
from pathlib import Path
import resource
import sys

import numpy as np
from threadpoolctl import threadpool_limits

from prefix import DOMAINS,read,split,task_root
from transfer_domain.visibility import agent_view
from ..amplitude.signals import check
from . import fit,records

HERE=Path(__file__).parent
COMPARATORS=("ema","pair","home")


def unobserved(folder,domain):
    tasks,eps=read(folder,domain,"o4")
    allowed=set(split(tasks)[1])
    counts={"initial_reply":0,"other_unscored":0}
    for ep in agent_view([p for p in eps if task_root(domain,p["task_id"]) in allowed]):
        last=None
        for j,msg in enumerate(ep["messages"]):
            if msg["role"]=="assistant" and last not in ("user","tool"):
                initial=j==0 and not msg.get("tool_calls")
                counts["initial_reply" if initial else "other_unscored"]+=1
            last=msg["role"]
    return counts


def choice(logits,options):
    check(logits.ndim==2 and logits.shape[1]==len(options) and np.all(np.isfinite(logits)))
    pred=np.argmax(logits,axis=1)
    tie=(logits==logits.max(axis=1,keepdims=True)).sum(axis=1)>1
    return [None if bad else options[j] for bad,j in zip(tie,pred,strict=True)]


def outcomes(block,guesses):
    check(len(guesses)==len(block.labels))
    good=np.array([p==q for p,q in zip(guesses,block.labels,strict=True)])
    binary=np.array([p is not None and bool(p)==bool(q) for p,q in zip(guesses,block.labels,strict=True)])
    first=np.array([p is not None and p[:1]==q[:1] for p,q in zip(guesses,block.labels,strict=True)])
    abstain=np.array([p is None for p in guesses])
    active=np.array([bool(p) for p in guesses])
    tool=np.array([bool(q) for q in block.labels])
    parallel=np.array([len(q)>1 for q in block.labels])
    starts=np.zeros(len(guesses),dtype=bool)
    if tool.any():
        offsets=np.unique(block.trials[tool],return_index=True)[1]
        starts[np.flatnonzero(tool)[offsets]]=True
    _,ids,n=np.unique(block.tasks,return_inverse=True,return_counts=True)
    matched=np.bincount(ids,weights=good)
    attempts=np.bincount(block.trials,weights=~good)==0
    check(len(attempts)==len(block.owners)==len(block.complete))
    strict=attempts&block.complete
    ok=lambda a:int(np.sum(a))
    report=dict(binary=ok(binary),first=ok(first),exact=ok(good),calls=ok(good&tool),
                first_calls=ok(good&starts),first_call_trials=ok(starts),
                parallel=ok(good&parallel),missed=ok(tool&~active&~abstain),
                wrong_call=ok(tool&active&~good),false_call=ok(~tool&active),ties=ok(abstain),
                macro=float((matched/n).mean()),trials=ok(attempts),tasks=ok(matched==n),
                successful_trials=ok(block.successes&attempts),strict_trials=ok(strict),
                strict_success=ok(strict&block.successes))
    check(report["binary"]>=report["first"]>=report["exact"])
    check(len(good)-ok(good)==sum(report[k] for k in ("missed","wrong_call","false_call","ties")))
    return report,dict(equal=matched/n,call=np.bincount(ids,weights=good&tool),
                       support=np.bincount(ids,weights=tool))


def paired(focal,other):
    sizes=focal["support"]
    check(np.array_equal(sizes,other["support"]))
    choose=np.random.default_rng(24122615).integers(0,len(sizes),size=(4000,len(sizes)))
    den=sizes[choose].sum(axis=1)
    ok=den>0
    diff=focal["equal"]-other["equal"]
    call=focal["call"]-other["call"]
    ci=lambda v:np.quantile(v,[.025,.975]).tolist()
    return dict(macro=float(diff.mean()),calls=float(call.sum()/sizes.sum()),
                macro_ci=ci(diff[choose].mean(axis=1)),valid_samples=int(ok.sum()),
                calls_ci=ci(call[choose].sum(axis=1)[ok]/den[ok]))


def evaluate(folder,binary,domain,locked):
    training,graph,actions,models,trial=fit.train(folder,binary,domain)
    for field in ("archive","choices","directory","models","graph"):
        check(locked[field]==trial[field])
    block=records.read(folder,domain,False)
    check(not set(training.tasks)&set(block.tasks))
    hidden=unobserved(folder,domain)
    check(sum(hidden.values())==block.skipped)
    view,config=records.channels(binary,block,graph)
    check(config["config"]==locked["states"]["config"])
    reports,series={},{}
    for name in fit.ARMS:
        logits=fit.scores(view,name,models[name])
        reports[name],series[name]=outcomes(block,choice(logits,actions))
    tests={k:paired(series["hepta"],series[k]) for k in COMPARATORS}
    accepted=all(v["macro"]>0 and v["calls"]>0 for v in tests.values())
    missing=sum(t not in actions for t in block.labels)
    return dict(archive=block.metadata(),unscored=hidden,states=config,unknown=missing,
                arms=reports,tests=tests,passes=accepted)


def run(folder,binaries):
    start=fit.mark()
    binary=binaries/"adaptive"
    lock=json.loads((HERE/"lock.json").read_bytes())
    check(sha256(binary.read_bytes()).hexdigest()==lock["rust"])
    for key,h in lock["sources"].items():
        check(h==sha256((HERE/key).read_bytes()).hexdigest())
    data={}
    for domain in DOMAINS:
        print("evaluating",domain,file=sys.stderr,flush=True)
        data[domain]=evaluate(folder,binary,domain,lock["domains"][domain])
    check(sum(r["archive"]["episodes"]+r["archive"]["empty"] for r in data.values())==220)
    return dict(domains=data,passes=all(t["passes"] for t in data.values()),
                elapsed=fit.duration(start),peak_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                child_kib=resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss,
                sources={k:sha256((HERE/k).read_bytes()).hexdigest() for k in ("lock.json","score.py")})


if __name__=="__main__":
    with threadpool_limits(limits=1):
        print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,allow_nan=False,indent=2))
