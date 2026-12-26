"""Pinned E6 analytical audit and fault-injected policy replay on synthetic worlds."""
from __future__ import annotations
import os
for key in ("OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","OMP_NUM_THREADS"):
    os.environ[key]="1"
import argparse
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from copy import deepcopy
import gzip
from hashlib import sha256
import json
from pathlib import Path
import sys
import numpy as np
import scipy
if __package__:
    from . import flux,repair
else:
    import flux,repair

HERE=Path(__file__).resolve().parent
PIN="f35f47bdecad65bb6a4527669503d0fa047e2c342858d63200cc0e8fe3ad9ec2"
SEED=637914218
if not __debug__:
    raise SystemExit("Use normal Python assertion checks.")


def load(evidence):
    global g,ctx
    assert sha256((evidence/"guard.py").read_bytes()).hexdigest()==PIN
    sys.path.insert(0,str(evidence.resolve()))
    import guard as g
    ctx=g.CTX


def audit(source,reset,alternative):
    c=source["core"]
    law=g.context.load_independent(c["raw"],31)
    errors=defaultdict(float)
    summary=[]
    examples=[]
    maximum=defaultdict(float)
    for row in c["tables"]:
        t,d=row["dt"],row["drive"]
        q=law.generator(d)
        p,z,f,density,report=flux.check(q,t)
        r=np.asarray(reset["core"]["generators"][str(d)])
        pr,zr,fr,_,_=flux.check(r,t)
        alias=np.asarray(alternative["core"]["generators"][str(d)])
        pa,za,fa,_,_=flux.check(alias,t)
        residuals=dict(report["residuals"],
            archived_generator=flux.maxabs(q-c["generators"][str(d)]),
            archived_table=flux.maxabs(p-row["matrix"]),
            reset_shift_first=flux.maxabs(f-fr),
            scale_alias_generator=flux.maxabs(alias-q),
            scale_alias_first=flux.maxabs(f-fa),
            scale_alias_transition=flux.maxabs(p-pa),
            scale_alias_counts=flux.maxabs(z-za))
        for k,value in residuals.items():
            errors[k]=max(errors[k],value)
        occupancy=p[:-2,-2:]
        diff=f-occupancy
        for k,value in dict(
            first_total_minus_endpoint=(diff.sum(1)).max(),
            repeated_entries=(z[:-2,:2].sum(1)-f.sum(1)).max(),
            total_expected_entries=z[:-2,:2].sum(1).max(),
            reset_change_endpoint=flux.maxabs(p-pr),
            reset_change_entries=flux.maxabs(z[:,:2]-zr[:,:2]),
            direction_endpoint_exceeds_own_first=(-diff).max(),
            poisson_cutoff=report["poisson_cutoff"],tail_estimate=report["tail_estimate"]).items():
            maximum[k]=max(maximum[k],float(value))
        # A maximal example, and a symmetric prior representative of the policy.
        worst=int(np.argmax(diff.sum(1)))
        for index,prior in ((worst,np.eye(33)[worst]),("prior_0.375",law.initial_mass(.375))):
            record=dict(dt=t,drive=d,initial=index,first=(prior[:-2]@f).tolist(),
                first_density=(prior[:-2]@density).tolist(),
                entered=(prior@z[:,:2]).tolist(),reset=(prior@z[:,2:]).tolist(),
                endpoint=(prior@p[:,-2:]).tolist())
            if index==worst:
                examples.append(record)
            else:
                summary.append(record)
    assert max(errors.values())<repair.EPS
    worst=max(examples,key=lambda x:sum(x["first"])-sum(x["endpoint"]))
    return dict(order=["lower","upper"], blocks=len(summary), upper_errors=dict(errors),
                extrema=dict(maximum), worst_total_gap=worst, symmetric_prior=summary)


def pack(model):
    return gzip.compress(g.codec.canonical(model),mtime=0)


def prepare():
    parent=g.codec.decode(g.E6)
    cases,reset=repair.inject(parent,g.context)
    audit_table=audit(parent,reset,cases["scale_alias"])
    modes=["raw_only","physical_only","generator_only","stale_gain","stale_reset","absorbing"]
    reports={}
    launched={"base":g.E6}
    fixed_id=None
    for name,m in {"base":parent,**cases}.items():
        report,fixed=repair.diagnose(m,g.context,g.codec,g.E6)
        denied,none=repair.diagnose(m,g.context,g.codec)
        assert none is None and denied["status"]=="quarantine_no_authority"
        reports[name]=dict(report,unanchored=denied["status"])
        if name in modes:
            assert fixed is not None and report["status"]=="rebuilt"
            clean=pack(fixed)
            decoded=g.codec.decode(clean)
            assert repair.outside(decoded)==repair.outside(parent)
            assert not any(repair.differences(decoded,parent).values())
            assert g.codec.canonical(decoded)==g.codec.canonical(fixed)
            if fixed_id is None:
                fixed_id=sha256(clean).hexdigest()
            assert sha256(clean).hexdigest()==fixed_id
            launched[name]=pack(m)
            launched["repaired"]=clean
        else:
            assert fixed is None
    assert reports["absorbing"]["table_pattern"]=="absorbing_first_hit"
    assert reports["scale_alias"]["status"]=="reject_coherent_revision"
    assert reports["coherent_revision"]["status"]=="reject_coherent_revision"
    assert reports["wrong_tag"]["status"]=="reject_other_fields"
    assert reports["base"]["status"]=="unchanged"
    # Strict restore uses the archived checkpoint, not a second numerical rebuild.
    restored=g.E6
    assert sha256(restored).hexdigest()==repair.PIN
    return launched,dict(operator=audit_table,diagnoses=reports,unique_rebuilt_sha256=fixed_id,
                         rebuilt_identical_to_archive_bytes=(launched["repaired"]==g.E6),
                         parent_preserved=True)


def initialize(evidence,blobs):
    global actors
    load(evidence)
    actors={}
    for k,raw in blobs.items():
        m=g.codec.decode(raw)
        del m["nominal_raw"]
        actors[k]=ctx.deploy["NumpyPolicy"](m)


def plans(p):
    methods={}
    diffs={}
    for label,actor in actors.items():
        choices={}
        def walk(state):
            key=g.context.canonical(state)
            if key in choices:
                return
            scores=actor.predict(p,state)["q"]
            assert np.isfinite(scores).all()
            action=int(np.argmax(np.where(ctx.legal(p,state),scores,-np.inf)))
            choices[key]=action
            if action not in g.TERMINAL:
                for child in g.children(p,state,action):
                    walk(child)
        walk(ctx.initial(p))
        methods[label]=choices
    # Fixed-state probes over the same parent tree, distinct from closed-loop plans.
    for key in methods["base"]:
        s=json.loads(key)
        ref=actors["base"].predict(p,s)
        for label,actor in actors.items():
            result=actor.predict(p,s)
            e=flux.maxabs(np.array(result["q"])-ref["q"])
            diffs[label]=max(diffs.get(label,0.),e)
    for label in ("raw_only","physical_only","generator_only"):
        assert diffs[label]==0 and methods[label]==methods["base"]
    return p,methods,diffs


def score_init(evidence):
    load(evidence)
    g.eval_init()


def score(record):
    public,methods,_=record
    reps,unique,labels={},{},{}
    for key,plan in methods.items():
        representative=reps.setdefault(g.context.canonical(plan),key)
        unique[representative]=plan
        labels[key]=representative
    original=g.LABELS
    g.LABELS=tuple(unique)
    try:
        items,_=g.score((public,unique,None))
    finally:
        g.LABELS=original
    return {(law,key):items[law,rep] for law in g.ex.LAWS for key,rep in labels.items()}


def run(args):
    load(args.evidence)
    blobs,result=prepare()
    seed,n=(88935204,6) if args.smoke else (SEED,256)
    worlds=g.worlds.sample(seed,n,"injected-operator")
    sig=lambda p:g.context.canonical({k:p[k] for k in g.worlds.DOMAIN})
    seen=[(g.SEED,g.N),(873246125,64),(711308921,256),(872531697,256),
          (717461095,1024),(388209461,4096),(391600723,512),(981107352,2048),
          (109277361,16),(962153404,64),(6328802691181,1024)]
    ids=set(map(sig,worlds))
    assert len(ids)==n and not ids.intersection(sig(p) for s,k in seen for p in g.worlds.sample(s,k,"prior"))
    with ProcessPoolExecutor(args.workers,initializer=initialize,initargs=(args.evidence,blobs)) as executor:
        records=list(executor.map(plans,worlds,chunksize=8))
    digest=sha256()
    for p,choices,_ in records:
        digest.update((g.context.canonical([p,choices])+"\n").encode())
    with ProcessPoolExecutor(args.workers,initializer=score_init,initargs=(args.evidence,)) as executor:
        scores=list(executor.map(score,records,chunksize=8))
    table={}
    for label in blobs:
        row=dict(plan_changes=sum(choices[label]!=choices["base"] for _,choices,_ in records),
            max_abs_q_drift=max(diffs[label] for _,_,diffs in records))
        for law in g.ex.LAWS:
            values=g.worlds.pool([s[law,label] for s in scores],g.ex.ETA)
            row[law]={key:float(values[key]) for key in ("J","pooled_CVaR95","calls","mean")}
            if label!="base":
                row[law]["delta_J"]=row[law]["J"]-table["base"][law]["J"]
        table[label]=row
    result.update(smoke=args.smoke,checkpoint=repair.PIN,seed=seed,worlds=n,adopted=False,
                  plan_sha256=digest.hexdigest(),metrics=table,versions=[sys.version.split()[0],
                  np.__version__,scipy.__version__],source={x:sha256((HERE/x).read_bytes()).hexdigest()
                  for x in ("flux.py","repair.py","replay.py","PROTOCOL.md")})
    return result


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workers",type=int,default=3)
    parser.add_argument("--smoke",action="store_true")
    parser.add_argument("--evidence",type=Path,default=HERE.parent/"neuron_evidence")
    print(json.dumps(run(parser.parse_args()),sort_keys=True,indent=2,allow_nan=False))
