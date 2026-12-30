"""Four online editing cycles and independent held-out offline browser interactions."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import numpy as np
from .alias_browser import Trial, lab
from .alias_field import Field, HERE, N
from . import alias_editor as e
from .scale_replay import require

ROUNDS = 4
WIDTH = 48
HELD = 96


def lock():
    path = HERE/"ALIAS_FROZEN.sha256"
    for name in [path,HERE/"FROZEN.sha256",HERE/"ANDROID_FROZEN.sha256"]:
        for line in name.read_text().splitlines():
            h,f = line.split()
            require(sha256((HERE/f).read_bytes()).hexdigest()==h,"changed "+f)
    return sha256(path.read_bytes()).hexdigest()


def partitions(q,L,hits,blocked):
    eq = lambda x,y:bool(hits[x,y])
    none = lambda x,y:False
    old = lambda x,y:x==y
    return dict(literal=e.choices(q,L,old,none),
                positive=e.choices(q,L,eq,none),
                both=e.choices(q,L,eq,lambda x,y:bool(blocked[x,y])))


def sample(trial,seed,index,hits,blocked):
    observed=trial.reset(seed)
    q,L=index.encode(*observed,learn=True)
    n=len(L)
    options=partitions(q,L,hits,blocked)
    masks=options["both"]
    trace=[]
    while True:
        m=e.probe(n,masks)
        if trace:
            trial.repeat(seed,observed)
        reward=trial.evaluate(m)
        trace.append((m,reward))
        masks=e.update(masks,m,e.distance(n,reward))
        if len(masks)==1:
            break
    truth=e.recovered(n,options["both"],trace)
    costs={k:e.cost(n,p,truth) for k,p in options.items()}
    require(costs["both"]==len(trace),"probe accounting")
    return e.Sample(q,L,truth),trace,costs


def snapshot(field,neg):
    return field.hits.copy(),neg.copy()


def packed_receipt(field,index,root,neg):
    rows=field.w["blocks.0.drive.weight"][7:7+N]
    return dict(vocabulary=list(index.ids),row_ids=root,all_rows=sha256(rows).hexdigest(),
                editor_i8=sha256(neg).hexdigest(),
                negative_pairs=int(np.count_nonzero(np.triu(neg,1))))


def chain(trial,field):
    index=e.Index()
    past=[]
    exclusions=np.zeros((N,N),dtype="i1")
    history=[snapshot(field,exclusions)]
    base=field.dense()
    prior=[]
    trials=[]
    for t in range(ROUNDS):
        costs=Counter()
        records=[]
        for j in range(WIDTH):
            seed=4313170+WIDTH*t+j
            item,trace,cost=sample(trial,seed,index,field.hits,exclusions)
            past.append(item)
            costs.update(cost)
            records.append([seed,item.query,item.labels,trace])
        root,neg,rounds=e.compile_archive(past,len(index.ids))
        exchange=field.exchange(prior,root)
        require(not np.any(exclusions<neg),"forgot negative relation")
        require(not np.any(history[-1][0]&~field.hits),"forgot positive relation")
        dense=field.dense()
        info=packed_receipt(field,index,root,neg)
        trials.append(dict(records=records,queries=costs,closure=rounds,exchange=exchange,weights=info,
                           classes=len(set(root)),names=len(index.ids),dense=dense))
        history.append(snapshot(field,neg))
        exclusions=neg
        prior=root
    full,negative,_=e.compile_archive(list(reversed(past)),len(index.ids))
    require(prior==full and np.array_equal(exclusions,negative),"order dependence")
    single=e.compile_archive(past,len(index.ids),singleton=True)[0]
    return base,history,trials,index,full,single


def test(trial,index,history,full,single):
    arms=["g"+str(i) for i in range(ROUNDS+1)]+["singleton","static_graph"]
    costs=[Counter() for _ in history]
    stats={a:Counter() for a in arms}
    targets=[]
    by_generation=[Counter() for _ in range(ROUNDS)]
    report=[]
    # No comparisons are fed back into any version, including the editor.
    rows_before=len(index.ids)
    for j in range(HELD):
        seed=5260770+j
        obs=trial.reset(seed)
        q,L=index.encode(*obs,learn=False)
        n=len(L)
        proposed={a:e.lexical_mask(q,L,lambda x,y:bool(h[x,y])) for a,(h,_) in zip(arms,history)}
        for a,reps in (("singleton",single),("static_graph",full)):
            table=reps+list(range(len(reps),N))
            proposed[a]=e.lexical_mask(q,L,lambda x,y:table[x]==table[y])
        require(proposed["g4"]==proposed["static_graph"],"symbolic control differs")
        # All version proposals fixed before the first reward. An actual replay
        # is used for every version even when the action mask is identical.
        measured={}
        for i,a in enumerate(arms):
            if i:
                trial.repeat(seed,obs)
            reward=trial.evaluate(proposed[a])
            measured[a]=reward
            stats[a]["perfect"]+=int(reward==1)
            stats[a]["wrong_boxes"]+=e.distance(n,reward)
            stats[a]["total_boxes"]+=n
            stats[a]["clicks"]+=proposed[a].bit_count()+1
        for i,diff in enumerate(by_generation):
            old,new=measured[arms[i]],measured[arms[i+1]]
            diff["new_success"]+=int(new==1 and old!=1)
            diff["lost_success"]+=int(new!=1 and old==1)
            diff["worse"]+=int(new<old)
            diff["better"]+=int(new>old)
        # Recover the truth in an isolated extra replay using no learned edges.
        # This only supports a counterfactual probe cost calculation.
        literal=partitions(q,L,*history[0])["literal"]
        trace=[]
        options=literal
        while True:
            m=e.probe(n,options)
            trial.repeat(seed,obs)
            reward=trial.evaluate(m)
            trace.append((m,reward))
            options=e.update(options,m,e.distance(n,reward))
            if len(options)==1:
                break
        truth=e.recovered(n,literal,trace)
        for name,mask in proposed.items():
            require((mask^truth).bit_count()==e.distance(n,measured[name]),"mixed episode")
            stats[name]["extraneous"]+=(mask & ~truth).bit_count()
        for table,(h,b) in zip(costs,history,strict=True):
            for key,ps in partitions(q,L,h,b).items():
                table[key]+=e.cost(n,ps,truth)
        targets.append(truth)
        report.append([seed,proposed,measured,trace])
    require(len(index.ids)==rows_before,"test leakage")
    successes=[stats[a]["perfect"] for a in arms[:ROUNDS+1]]
    cost_curve=[k["both"] for k in costs]
    return dict(total=HELD,stats=stats,transitions=by_generation,costs=costs,trials=report,
                masks_sha256=sha256(bytes(targets)).hexdigest(),
                strict_growth=all(b>a for a,b in zip(successes,successes[1:])),
                strict_cost_reduction=all(b<a for a,b in zip(cost_curve,cost_curve[1:])),
                superior_to_equal_evidence=successes[-1]>stats["static_graph"]["perfect"])


def run(root):
    frozen=lock()
    field=Field(root)
    with lab.sync_playwright() as p:
        browser=lab.new_browser(p)
        version=browser.version
        trial=Trial(browser)
        base,history,trials,index,full,single=chain(trial,field)
        training_runs,training_calls=trial.runs,trial.calls
        held=test(trial,index,history,full,single)
        counts=dict(episodes=trial.runs,train_episodes=training_runs,
                    hia_calls=trial.calls,train_hia_calls=training_calls)
        trial.close()
        browser.close()
    require(field.install([])["full_sha256"]==field.zero,"rollback to initialized child")
    require(frozen==lock(),"changed protocol")
    return dict(freeze=frozen,parent=field.parent,initial=field.zero,base=base,training=trials,held=held,
                version=version,counts=counts,external_effects=0)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("weights",type=Path)
    report=run(p.parse_args().weights)
    print(json.dumps(report,separators=(",",":"),allow_nan=False,sort_keys=True))
