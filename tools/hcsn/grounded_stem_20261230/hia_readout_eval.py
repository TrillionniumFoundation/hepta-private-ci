"""All four languages, no top-two shortlist, no examples or individual records exported."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys
from time import monotonic_ns as now
import numpy as np
from tools.hcsn.grounded_stem_20261230 import bind_eval as b
if __package__:
    from . import hia_readout as v
else:
    import hia_readout as v

HERE=Path(__file__).resolve().parent
need=v.need
fp=b.m.c.fingerprint


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def pins(vm):
    import hepta.hia_program as engine
    import hepta.hia_program_runtime as runtime
    need(all(Path(mod.__file__).resolve()==(vm/"hepta"/(name+".py")).resolve()
             for mod,name in ((engine,"hia_program"),(runtime,"hia_program_runtime"))),"VM source")
    root=b.HERE
    for row in (root/"bind_release.sha256").read_text().splitlines():
        pin,f=row.split()
        need(digest(root/f)==pin,"release")
    ref=json.loads((root/"bind_results.json").read_bytes())
    plan=json.loads((root/"bind_plan.json").read_bytes())
    need(b.lock(vm)==ref["frozen"] and plan["settings"]["main"]["alpha"]==[4,0,1],"frozen")
    return dict(results=digest(root/"bind_results.json"),plan=digest(root/"bind_plan.json"),
                readback=digest(root/"massive_readback.json"),vm=digest(root/"hia-vm-sources.sha256"),
                files={f:digest(HERE/f) for f in ("hia_readout.py","hia_readout_eval.py")}),plan,ref


def events(held,ref):
    matcher=b.m.Matcher(b.m.content()[0])
    labels=[]
    streams=[]
    digests={}
    sizes={}
    for lang in b.m.LANG:
        ids,text,y,origin=b.inputs(held,lang)
        need(ref["sources"][lang]["digest"]==origin,"data")
        if streams:
            need(ids==order,"IDs")
        else:
            order=ids
        labels.append(y)
        active=[]
        for raw in text:
            addresses=matcher.active(lang,raw)
            extra=b.b.match(lang,raw)[1]
            if extra>=0:
                addresses.append(946+extra)
            active.append(v.active(addresses))
        streams.append(active)
        digests[lang]=origin
        sizes[lang]=dict(n=len(active),unique=len(set(active)),events=histogram(active))
    return [r for group in zip(*streams,strict=True) for r in group],labels,digests,sizes


def histogram(items):
    counts=Counter(map(len,items))
    return [counts[i] for i in range(9)]


def evaluate(table,stream,deduplicate):
    v.build.cache_clear()
    start=now()
    frozen=v.rows(table)
    instances=list(dict.fromkeys(stream)) if deduplicate else stream
    outputs=np.empty((len(instances),64),dtype="<i8")
    groups=[[] for _ in range(9)]
    for index,addresses in enumerate(instances):
        groups[len(addresses)].append(index)
    observation=sha256()
    stats=[]
    wall=0
    actual=0
    for k,group in enumerate(groups):
        metrics={}
        for cursor in range(0,len(group),v.MAX_BATCH):
            ids=group[cursor:cursor+v.MAX_BATCH]
            chosen=[instances[i] for i in ids]
            bsz=len(ids)
            if bsz not in metrics:
                metrics[bsz]=dict(**v.identity(k,bsz),calls=0,steps=0,vm_ns=0)
            meta=metrics[bsz]
            answer,receipt,duration=v.invoke(frozen,chosen)
            steps=receipt["steps"]
            need(steps==2+bsz*(426+60*k) and receipt["status"]=="returned"
                 and receipt["program_sha256"]==meta["sha256"] and receipt["word_bits"]==64
                 and receipt["resources"]["peak_bytes"]==0 and not receipt["source_used"]
                 and receipt["claims"]["finite_core_execution"],"VM execution")
            meta["calls"]+=1
            meta["steps"]+=steps
            meta["vm_ns"]+=duration
            actual+=bsz
            wall+=duration
            outputs[ids]=answer
            # input_sha256 of the interpreter is not a hash of this packet of scalar arguments.
            observation.update(bytes.fromhex(meta["sha256"]))
            observation.update(np.asarray(chosen,dtype="<i8").tobytes())
            observation.update(answer.tobytes())
        stats.extend(metrics.values())
        print("unique" if deduplicate else "all",k,actual,file=sys.stderr,flush=True)
    need(actual==len(instances),"unexecuted requests")
    if deduplicate:
        positions={x:i for i,x in enumerate(instances)}
        outputs=outputs[[positions[x] for x in stream]]
    report=dict(mode="unique" if deduplicate else "all",evaluated_rows=actual,
                projected_rows=len(stream)-actual,vm_ns=wall,elapsed_ns=now()-start,
                calls=sum(x["calls"] for x in stats),ticks=sum(x["steps"] for x in stats),
                event_counts=histogram(instances),observations=observation.hexdigest(),
                core_programs=stats,all_outputs=fp(outputs))
    return outputs,report


def check_outputs(table,stream,outputs,alpha,ref,name):
    # The only host arithmetic on scores runs AFTER every VM prediction.
    reference=np.array([table[list(key)].sum(0) for key in stream])
    order=np.argsort(-reference,axis=1,kind="stable")
    best=np.take_along_axis(reference,order[:,:2],axis=1)
    decision=np.where((best[:,0]>=5)&(best[:,0]-best[:,1]>=2),order[:,0],-1)
    need(np.array_equal(outputs[:,:60],reference) and np.array_equal(outputs[:,60],order[:,0])
         and np.array_equal(outputs[:,61:63],best) and np.array_equal(outputs[:,63],decision),"score check")
    seal=dict(alpha=alpha,positions=int(reference.size),table=fp(table),
              scores=fp(outputs[:,:60]),decisions=fp(outputs[:,63]))
    need(seal==ref["seals"][name],"legacy output")
    return seal,dict(stable_argmax=fp(outputs[:,60]),two_values=fp(outputs[:,61:63]),
                     below=int(np.sum(best[:,0]<5)),ties=int(np.sum(best[:,0]==best[:,1])),
                     low_gap_over_min=int(np.sum((best[:,0]>=5)&(best[:,0]-best[:,1]<2))))


def run(args):
    origin,plan,ref=pins(args.vm)
    stream,labels,digests,sizes=events(args.held,ref)
    parent=b.e.physical(args.folder)
    main=plan["settings"]["main"]["alpha"]
    table=b.b.tensor(parent,main)
    need(fp(table)==plan["writes"]["steps"][-1]["logical"],"readback")
    unique,quick=evaluate(table,stream,True)
    every,full=evaluate(table,stream,False)
    need(np.array_equal(unique,every),"deduplicated path")
    parent_out,previous=evaluate(b.b.tensor(parent,[0]*3),stream,True)
    seals={}
    summary={}
    for name,rows,params in (("main",every,main),("parent",parent_out,[0]*3)):
        seals[name],summary[name]=check_outputs(b.b.tensor(parent,params),stream,rows,params,ref,name)
    truth=b.p.gold(labels)
    for name,rows in (("main",every),("parent",parent_out)):
        score=b.r.outcome(rows[:,63],truth)
        need(all(score[k]==ref["all"]["scores"][name][k] for k in ("total","per","joint")),"tally")
        summary[name]["counts"]=score
    need(pins(args.vm)[0]==origin,"source drift")
    return dict(schema="hepta.local.hia.readout.v1",pins=origin,sources=digests,groups=sizes,
                main=full,main_unique=quick,parent_unique=previous,seals=seals,summary=summary,
                device_actions=0,production=False,trained=False,new_holdout=False)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for name in ("vm","folder","held"):
        p.add_argument(name,type=Path)
    print(json.dumps(run(p.parse_args()),sort_keys=True,indent=2))
