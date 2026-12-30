"""Retrospective integration, not new trials. Run as a package module."""
import argparse
from collections import Counter
from contextlib import contextmanager
from hashlib import sha256
import json
from pathlib import Path

from . import physical_actions as core
import hia_action
import human_controls
from pixel_data import HELD, observation, records, references
import pixel_policy as phone
import propose_probe
from policy import Trace, CELLS


def variants(phrases,screen,t):
    for n in screen:
        for i,p in enumerate(phrases):
            if abs(i-t)>3:
                continue
            f=phone.fields(p,n)
            if f[1] or f[6]:
                yield n["index"],i,f+(abs(i-t),0,int(i<t),n["index"])


def task_observations(data):
    for s in HELD:
        for k,raw in enumerate(records(data,s)):
            obs=observation(raw)
            yield s,k,obs["instruction"],obs["screens"],raw


def choices(scores,phrases,nodes,t,trace):
    # No shortlist and no raw linear scores here. Resolve co-referent phrases
    # per node before passing integer physical readouts to the reference VM.
    options={}
    for idx,i,row in variants(phrases,nodes,t):
        f=row[:11]+(int(trace.seen(i)),)+row[12:]
        value=scores[("android",f)]
        if idx not in options or value>options[idx][0]:
            options[idx]=(value,i,idx)
    return list(options.values())


def rollout(scores,instruction,screens):
    phrases=phone.split(instruction)
    trace=Trace("full",phone.KERNEL)
    for t,screen in enumerate(screens):
        if not 1<=len(phrases)<=31 or t>=31:
            yield None
            continue
        rows=choices(scores,phrases,screen,t,trace)
        if not rows:
            yield None
            continue
        # Original history uses the first maximizing node even on a refused tie.
        score,chosen,_=max(rows,key=lambda row:row[0])
        if score>=phone.THRESHOLD:
            trace.tick(chosen)
        rows=sorted(rows,key=lambda row:-row[0])[:64]
        ix,_=hia_action.choose([[v] for v,_,_ in rows],[1],phone.THRESHOLD,1)
        yield None if ix<0 else (phrases[rows[ix][1]][0],rows[ix][2])


@contextmanager
def web_head(reader):
    mapping={tuple(v.w):k for k,v in CELLS.items()}
    original=hia_action.choose
    def replace(rows,weights,threshold,margin):
        role=mapping[tuple(weights)]
        keys=[(role,tuple(f)) for f in rows]
        if isinstance(reader,set):
            reader.update(keys)
            return -1,[0]*len(rows)
        return original([[reader[k]] for k in keys],[1],threshold,margin)
    hia_action.choose=replace
    try:
        yield
    finally:
        hia_action.choose=original


def gather(data,web):
    keys=set()
    with web_head(keys):
        human_controls.run(web)
        propose_probe.run()
    for _,_,instruction,screens,_ in task_observations(data):
        phrases=phone.split(instruction)
        for t,screen in enumerate(screens):
            for _,_,f in variants(phrases,screen,t):
                keys.add(("android",f))
                keys.add(("android",f[:11]+(1,)+f[12:]))
    # Separate legal circuit checks for all roles. No task labels.
    for role in core.ROLES:
        ix=core.ROLES.index(role)
        d=14 if role=="android" else 18
        for row in [core.NORMS[ix,:d]*0,core.NORMS[ix,:d]]:
            keys.add((role,tuple(map(int,row))))
        for j,bound in enumerate(core.NORMS[ix,:d]):
            for u in sorted({1,int(bound)}):
                keys.add((role,tuple(u if k==j else 0 for k in range(d))))
    return sorted(keys)


def evaluate(scores,data,web):
    with web_head(scores):
        human=human_controls.run(web)
        probes=propose_probe.run()
    reference=json.loads((core.HERE/"human_controls_results.json").read_bytes())
    frozen=json.loads((core.HERE/"propose_receipts.json").read_bytes())
    log=sha256()
    counts=Counter()
    # All predictions precede the reference comparison for their task.
    for shard,k,ins,screens,raw in task_observations(data):
        predicted=list(rollout(scores,ins,screens))
        gold=references(raw)
        counts["tasks"]+=1
        counts["perfect"]+=int(predicted==gold)
        for t,(answer,expected) in enumerate(zip(predicted,gold,strict=True)):
            status="abstain" if answer is None else "proposal"
            row=[shard,k,t,status,answer]
            log.update((json.dumps(row,separators=(",",":"))+"\n").encode())
            counts["steps"]+=1
            counts["abstain"]+=int(answer is None)
            counts["correct"]+=int(answer==expected)
    frozen_phone=json.loads((core.HERE/"pixel_comparison.json").read_bytes())
    return dict(android=counts,decisions=log.hexdigest(),
                phone_identical=log.hexdigest()==frozen_phone["summaries"]["policy"]["decisions_sha256"],
                web_human=human["aggregate"],human_summary_identical=human==reference,
                proposals=probes["counts"],probe_receipts_identical=probes==frozen)


def run(args):
    keys=gather(args.data,args.web)
    report=json.loads((core.HERE/"scale_results.json").read_bytes())
    panel={}
    exemplar=None
    for scale in args.scales:
        w,heads,c,arch=core.build(args.weights,report,scale)
        out,info=core.forward(w,heads,c,keys)
        arch["score_validation"]=info
        arch["first_score_table_equal"]=exemplar is None or exemplar==out
        if exemplar is None:
            exemplar=out
        panel[scale]=arch
        del w,heads
    if not all(row["first_score_table_equal"] for row in panel.values()):
        raise ValueError("unequal physical score tables")
    return dict(scales=panel,metrics=evaluate(exemplar,args.data,args.web),
                ablate_readout=evaluate(dict.fromkeys(keys,0),args.data,args.web),
                procedures={k:sha256((core.HERE/k).read_bytes()).hexdigest()
                            for k in ("physical_ui.py","physical_actions.py","pixel_policy.py",
                                      "policy.py","weights.json","scale_visit_dense.py")})


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for folder in ("weights","data","web"):
        parser.add_argument(folder,type=Path)
    parser.add_argument("--scales",nargs="+",default=["0.1B","0.5B","1B"])
    print(json.dumps(run(parser.parse_args()),indent=2,allow_nan=False))
