"""Pre-score physical experiment. This module never parses an answer field."""
import sys,json,tempfile
from pathlib import Path
from time import perf_counter as now
from .source import load,PAIR,bind,check
from ..fact_feedback_20261229.source import EMPTY,first_unanswered,choose
from ..fact_feedback_20261229.write import existing,append,restore
from ..fact_feedback_20261229.lineage import existing_at,measure,Writer
from ..multihop_20261229.physical import Resident
from ..multihop_20261229.facts import direct,CAPACITY


def parent(kit,original,active,writer):
    model=Resident(kit)
    if original:
        model.configure(original)
        model.overwrite(range(len(original)),[active[k] for k in original],writer)
    else:
        model.configure([(1,1)])
        model.tensors['blocks.0.drive.weight'][0,:225]=0
        for i in (0,6,12,18):
            model.tensors[f'blocks.{i}.drive.weight'][0,:225]=0
            model.tensors[f'blocks.{i}.drive.bias'][0]=-24
        model.output_columns=0
    return model


def install(model,adds,writer):
    t=now()
    base=model.digest()
    old=existing(model)
    n=model.output_columns
    t0=now()
    log,delta=append(model,adds,writer)
    t1=now()
    after=model.digest()
    check(existing_at(model,n)==old,'old slots')
    check(not any(model.evaluate(EMPTY)[0]),'invalid')
    restore(model,log)
    check(model.digest()==base,'restore')
    append(model,adds,writer)
    check(model.digest()==after,'reapply')
    return dict(start=base,end=after,cost=delta,seconds=t1-t0,including_verification=now()-t,
                all_existing=n,protected_sha256=old,abstain=len(EMPTY),restored=True,
                inserted=bind(sorted(adds.items())))


def run(kit,source,writer,name):
    _,source_db,amb,original,groups,samples,meta=load(source,name)
    proposal,transfer=groups
    check(proposal and transfer,'two groups')
    t=now()
    active={k:source_db[k] for k in original}
    model=parent(kit,original,active,writer)
    start=model.digest()
    setup=now()-t
    tp=now()
    checkpoint=[]
    cache=set()
    history=[]
    compiled=[]
    for gen in range(5):
        y,perf=measure(model,proposal)
        tab=now()
        check(y==direct(active,proposal),'proposal partial path')
        table=now()-tab
        checkpoint.append(dict(generation=gen,weights=model.digest(),proposal=perf,keys=len(active),
                              table_seconds=table))
        if gen<4:
            missing=first_unanswered(proposal,y)
            adds,stats=choose(missing,active,source_db,amb)
            stats['uncached_calls']=len(set(missing)-cache)
            cache.update(missing)
            check(not active.keys()&adds.keys(),'replacement')
            verification=install(model,adds,writer)
            history.append(adds)
            checkpoint[-1].update(misses=stats,edit=verification)
        compiled.append(list(active))
        if gen<4:active.update(adds)
        print(name,gen,len(active),file=sys.stderr,flush=True)
    build_time=now()-tp
    del model
    # Transfer observations are isolated from proposal construction, including in RAM.
    timings=[]
    transcript={}
    baseline=list(compiled[1])
    match=baseline+sorted(source_db.keys()-set(baseline))[:len(active)-len(baseline)]
    check(len(match)==len(active),'same write count')
    for g,keys in enumerate(compiled+[match]):
        s=now()
        model=parent(kit,keys,source_db,writer)
        sha=model.digest()
        if g<5:check(sha==checkpoint[g]['weights'],'reconstruct')
        rebuilt=now()-s
        y,perf=measure(model,transfer)
        tab=now()
        check(y==direct({k:source_db[k] for k in keys},transfer),'transfer paths')
        table=now()-tab
        transcript[str(g)]=y
        timings.append(dict(arm=g,keys=len(keys),weights=sha,transfer=perf,
                            seconds_setup=rebuilt,table_seconds=table))
        del model
    transcript['full']=direct(source_db,transfer)
    # The no-replay policy can only see the identical first miss on all four passes.
    d={k:source_db[k] for k in original}
    fixed=direct(d,proposal)
    held=first_unanswered(proposal,fixed)
    cached=0
    for _ in range(4):
        z,_=choose(held,d,source_db,amb)
        d.update(z)
        cached+=len(set(held))
    check(list(d)==compiled[1] and direct(d,transfer)==transcript['1'],'frozen control')
    receipt=dict(data=name,protocol='06d579fab796c87524db2d8e8524d342921bee03',
        parent=start,source=meta,native=writer.report,rounds=checkpoint,transfer=timings,
        frozen_calls=cached,frozen_distinct=len(set(held)),actual_calls=sum(v['misses']['distinct'] for v in checkpoint[:-1]),
        actual_distinct=len(cache),same_write_control=bind(match),max_direct=bind(transcript['full']),
        answers_seal=bind(transcript),seconds_setup=setup,seconds_four=build_time,total_seconds=now()-t)
    return receipt,transcript


if __name__=='__main__':
    kit,src,target=map(Path,sys.argv[1:4])
    target.mkdir(exist_ok=True,parents=True)
    with tempfile.TemporaryDirectory() as tmp:
        writer=Writer(tmp)
        for name in sys.argv[4:] or PAIR:
            report,paths=run(kit,src,writer,name)
            (target/(name+'.paths')).write_text(json.dumps(paths,separators=(',',':')))
            (target/(name+'.json')).write_text(json.dumps(report,indent=2)+'\n')
