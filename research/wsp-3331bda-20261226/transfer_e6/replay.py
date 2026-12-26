"""E6 transfer diagnostic on published fingerprints. Writes only aggregates to stdout."""
from __future__ import annotations
import os
for key in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS"):
    os.environ[key]="1"
import argparse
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
    from . import symmetry as sym
else:
    import symmetry as sym

if not __debug__:
    raise SystemExit("Numerical checks require assertions.")
HERE=Path(__file__).resolve().parent
ARCHIVE="research/wsp_root_policy_edit_20261222_a467/confirmation_models"
PINS={
    "adam": ("adam_anchor_occupancy_r0.0001_lr0.001_s1000_a0.25","66240c139e38315477cb6e79c68394b6306e6b187a2b2bff2128ac4b4748f9e7"),
    "abs_occ": ("direct_absolute_occupancy_r0.0001_a0.5","1d25bfbc066de4858640301f3f1549e2673e01a4987dd2325c4b4b5d2c4c7659"),
    "abs_uni": ("direct_absolute_uniform_r0.0001_a0.25","5cefeb752fae2325e9bb8d4b22a21fc96143b7e46fdbc19de8e5121c05d53a27"),
    "anchor_occ": ("direct_anchor_occupancy_r0.0001_a0.25","06c79a7f5a771b94dde7995f1e062213bf76e3db3a9e467698cb41ab71a88039"),
    "anchor_uni": ("direct_anchor_uniform_r0.0001_a0.25","8a54f478387eacc5ddcdef3f39fe05f566b6c152bca693cb3278e7069e5f0b10"),
    "r3": ("r3","90bfccc4a25c7facf56fa960f6cd613ee994602a7ed7cc97b3e9ec8ea80b1aff")}
SEED=872531697
FIRST=541321
REPEATS=16
METHODS=("blind","order_only","signed")
VARIANTS=("identity","order","sign","both")


def load(evidence):
    global g,ctx
    assert sha256((evidence/"guard.py").read_bytes()).hexdigest()=="f35f47bdecad65bb6a4527669503d0fa047e2c342858d63200cc0e8fe3ad9ec2"
    sys.path.insert(0,str(evidence.resolve()))
    import guard as g
    ctx=g.CTX


def transform(seed, variant):
    rng=np.random.default_rng(seed)
    p=rng.permutation(48)
    s=rng.choice([-1,1],48)
    return (p if variant in ("order","both") else np.arange(48),
            s if variant in ("sign","both") else np.ones(48,dtype=int))


def task_stress(p):
    # Same stress settings as confirm_suffix.py. These are task sensor faults.
    return dict(p, failure_probability=.40, latency_price=.03, repair_price=.10,
                read_price=[1.5*v for v in p["read_price"]], read_delay=[2]*6)


def source_edits(folder):
    parent=g.codec.decode(g.E6)
    edits, summary, raw={}, {}, {}
    for label,(name,digest) in PINS.items():
        payload=(folder/(name+".json.gz")).read_bytes()
        assert sha256(payload).hexdigest()==digest
        candidate=g.codec.decode(payload)
        assert g.codec.protected(parent)==g.codec.protected(candidate)
        assert g.codec.protected_words(parent)==g.codec.protected_words(candidate)
        delta=sym.head(candidate["network"])-sym.head(parent["network"])
        regenerated,receipt=g.codec.apply(g.E6,delta,g.F(5,8))
        updated=g.codec.decode(regenerated)
        diff=sym.head(updated["network"])-sym.head(candidate["network"])
        assert g.codec.restore(regenerated,g.E6,receipt)==g.E6
        summary[label]=dict(source_sha256=digest, coordinate_changes=int(np.count_nonzero(delta)),
            norm=float(np.linalg.norm(delta)), additive_roundtrip_difference_count=int(np.count_nonzero(diff)),
            additive_roundtrip_max=float(np.abs(diff).max()))
        edits[label]=delta
        raw[label+"_archive"]=payload
        raw[label+"_source"]=regenerated
    return edits,summary,raw


def build(folder):
    edits,summary,raw=source_edits(folder)
    source=g.codec.decode(g.E6)
    p,s=transform(FIRST,"both")
    target=deepcopy(source)
    target["network"]=sym.transform(source["network"],p,s)
    p2,s2=sym.recover_parent(source,target)
    assert np.array_equal(p,p2) and np.array_equal(s,s2)
    transformed=gzip.compress(g.codec.canonical(target),mtime=0)
    raw.update(parent=g.E6,reindexed=transformed)
    for key,delta in edits.items():
        for method,change in zip(METHODS,(delta,sym.transport(delta,p2,np.ones(48)),sym.transport(delta,p2,s2))):
            candidate,receipt=g.codec.apply(transformed,change,g.F(5,8))
            assert g.codec.restore(candidate,transformed,receipt)==transformed
            raw[key+"_"+method]=candidate
        # Signed alignment must reproduce every additively replayed network value.
        sym.recover_parent(g.codec.decode(raw[key+"_source"]),g.codec.decode(raw[key+"_signed"]))
    bias=g.EDIT
    assert np.array_equal(bias,sym.transport(bias,p2,s2))
    raw["bias_source"]=g.CANDIDATE
    raw["bias_blind"],receipt=g.codec.apply(transformed,bias,g.F(5,8))
    assert g.codec.restore(raw["bias_blind"],transformed,receipt)==transformed
    checks=dict(source_edits=summary, rejected=list(sym.probes(source,p,s)),
                core_sha256=sha256(g.codec.canonical(source["core"])).hexdigest(),
                unchanged_outside_edit_rows=True, restored=True)
    return raw,edits,checks


def init_actor(evidence,raw):
    global actors
    load(evidence)
    actors={}
    for k,payload in raw.items():
        model=g.codec.decode(payload)
        del model["nominal_raw"]
        actors[k]=ctx.deploy["NumpyPolicy"](model)


def plan(p):
    cache, all_plans = {}, {}
    hidden,masks=[],[]
    def represent(public,state):
        key=g.context.canonical(state)
        if key not in cache:
            cache[key]=g.BASE.represent(public,state)
        return cache[key]
    for label,actor in actors.items():
        chosen={}
        def visit(state):
            key=g.context.canonical(state)
            if key in chosen:
                return
            q=actor.predict(p,state)["q"]
            legal=ctx.legal(p,state)
            a=int(np.argmax(np.where(legal,q,-np.inf)))
            if label=="parent":
                m,b,x=represent(p,state)
                net=g.BASE.network
                h=np.tanh(net["w1"] @ np.r_[x,m,b]+net["b1"])
                assert np.allclose(np.array(q)[1:4],(net["w2"]@h+net["b2"])[:3],rtol=0.,atol=1e-14)
                hidden.append(h)
                masks.append(legal)
            chosen[key]=a
            if a not in g.TERMINAL:
                for child in g.children(p,state,a):
                    visit(child)
        # Only pure reindexings of E6 are replayed, verified against identical physics.
        actor.represent=represent
        try:
            visit(ctx.initial(p))
        finally:
            del actor.represent
        all_plans[label]=chosen
    assert all_plans["parent"]==all_plans["reindexed"]
    assert all_plans["bias_source"]==all_plans["bias_blind"]
    for label in PINS:
        assert all_plans[label+"_signed"]==all_plans[label+"_source"]
    return p,all_plans,np.array(hidden),np.array(masks)


def score_init(evidence):
    load(evidence)
    g.eval_init()


def score(record):
    p,plans=record
    keys,unique,mapping={}, {}, {}
    for k,d in plans.items():
        rep=keys.setdefault(g.context.canonical(d),k)
        unique[rep]=d
        mapping[k]=rep
    labels=g.LABELS
    g.LABELS=tuple(unique)
    try:
        values,_=g.score((p,unique,None))
    finally:
        g.LABELS=labels
    return {(law,k):values[law,rep] for k,rep in mapping.items() for law in g.ex.LAWS}


def prediction(net,h,masks):
    _,_,w,b=sym.arrays(net)
    logits=h@w.T+b
    p=g.BASE.sigmoid(logits[:,3])
    q=np.c_[np.zeros(len(h)),logits[:,:3],1-2*p,2*p-1]
    return q, np.argmax(np.where(masks,q,-np.inf),axis=1)


def local(records,edits):
    source=g.BASE.network
    h=np.concatenate([x[2] for x in records])
    masks=np.concatenate([x[3] for x in records])
    n=np.array([len(x[2]) for x in records])
    starts=np.cumsum(n)-n
    def world_avg(x):
        return np.add.reduceat(x,starts)/n
    raw,initial=prediction(source,h,masks)
    boot=np.random.default_rng(588160).integers(len(n),size=(4096,len(n)))
    labels=list(edits)
    delta=np.stack(list(edits.values()))
    def targets(hidden,base_q,deltas):
        update=np.einsum("nd,lad->lna", np.c_[hidden,np.ones(len(h))],deltas,optimize=True)
        q=np.broadcast_to(base_q,(len(labels),len(h),6)).copy()
        q[:,:,1:4]+=update
        return update,np.argmax(np.where(masks[None,:,:],q,-np.inf),axis=2)
    ref,action=targets(h,raw,delta)
    target_top=np.argsort(-np.linalg.norm(delta[:,:,:-1],axis=1), axis=1)[:,:8]
    tables={}
    for variant in VARIANTS:
        data={m:[] for m in METHODS}
        errors={m:[] for m in METHODS}
        overlap=[]
        changed=[]
        aligned_changes=[]
        base_err=0.
        for seed in range(FIRST,FIRST+REPEATS):
            p,s=transform(seed,variant)
            target=sym.transform(source,p,s)
            ii,ss=sym.recover(source,target)
            assert np.array_equal(p,ii) and np.array_equal(s,ss)
            changed.append(sym.changed(source,target))
            aligned_changes.append(sym.changed(sym.transform(source,ii,ss),target))
            assert aligned_changes[-1]==0
            shifted=h[:,p]*s
            base,choice=prediction(target,shifted,masks)
            assert np.array_equal(choice,initial)
            base_err=max(base_err,float(np.abs(base-raw).max()))
            for k in target_top:
                overlap.append(len(set(k).intersection(ii[k]))/8)
            for method,d in zip(METHODS,(delta,delta[:,:,np.r_[ii,48]],
                                         delta[:,:,np.r_[ii,48]]*np.r_[ss,1])):
                effect,chosen=targets(shifted,base,d)
                data[method].append(world_avg(np.mean(chosen!=action,axis=0)))
                errors[method].append(world_avg(np.mean((effect-ref)**2,axis=(0,2))))
        table={"naive_changed_values_mean":float(np.mean(changed)),
               "aligned_changed_values":int(max(aligned_changes)),"top8_overlap_blind":float(np.mean(overlap)),
               "parent_q_max_abs":base_err}
        for method in METHODS:
            diffs=np.mean(data[method],axis=0)
            table[method]=dict(action_mismatch=float(diffs.mean()),
                  world_bootstrap_95=np.quantile(diffs[boot].mean(axis=1),[.025,.975]).tolist(),
                  change_rmse=float(np.sqrt(np.mean(errors[method]))))
        tables[variant]=table
    return dict(parent_states=len(h),variants=tables)


def aggregate(plans,results):
    answer={}
    for label in plans[0][1]:
        ref="parent" if label in ("parent","reindexed") else next(
            k+"_source" for k in [*PINS,"bias"] if label.startswith(k+"_"))
        row={"changed_plans":sum(x[1][label]!=x[1][ref] for x in plans)}
        for law in g.ex.LAWS:
            metrics=g.worlds.pool([x[law,label] for x in results],g.ex.ETA)
            row[law]={k:float(metrics[k]) for k in ("mean","J","calls","pooled_CVaR95")}
        answer[label]=row
    return answer


def report_drift(table,world_count):
    output={}
    for method in METHODS:
        row={"plans":len(PINS)*world_count,
             "changed_plans":sum(table[k+"_"+method]["changed_plans"] for k in PINS)}
        for law in g.ex.LAWS:
            diff=np.array([table[k+"_"+method][law]["J"]-table[k+"_source"][law]["J"] for k in PINS])
            row[law]=dict(mean_delta_J=float(diff.mean()), mean_absolute_delta_J=float(abs(diff).mean()))
        output[method]=row
    return output


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evidence",type=Path,default=HERE.parent/"neuron_evidence")
    parser.add_argument("--models",type=Path)
    parser.add_argument("--workers",type=int,default=3)
    parser.add_argument("--smoke",action="store_true")
    args=parser.parse_args()
    load(args.evidence)
    models=args.models or g.ex.ROOT/ARCHIVE
    raw,edits,checks=build(models)
    seed,count=(102441,8) if args.smoke else (SEED,256)
    public=g.worlds.sample(seed,count,"transfer")
    previous=[(717461095,1024),(388209461,4096),(g.SEED,g.N),(6328802691181,1024),
              (391600723,512),(981107352,2048),(109277361,16),(962153404,64),
              (873246125,64),(711308921,256)]
    sig=lambda p:g.context.canonical({k:p[k] for k in g.worlds.DOMAIN})
    ids=set(map(sig,public))
    assert len(ids)==len(public)
    assert not ids.intersection(sig(p) for s,n in previous for p in g.worlds.sample(s,n,"previous"))
    result=dict(smoke=args.smoke,world_seed=seed,worlds=count,checks=checks,transformation_seed=FIRST,
                repeats=REPEATS,adopted=False,versions=[sys.version.split()[0],np.__version__,scipy.__version__],
                source={k:sha256((HERE/k).read_bytes()).hexdigest()
                        for k in ("replay.py","symmetry.py","PROTOCOL.md")})
    with ProcessPoolExecutor(args.workers,initializer=init_actor,initargs=(args.evidence,raw)) as pool:
        records=list(pool.map(plan,public+list(map(task_stress,public)),chunksize=4))
    seal=sha256()
    for p,actions,_,_ in records:
        seal.update((g.context.canonical([p,actions])+"\n").encode())
    result["plans_sha256"]=seal.hexdigest()
    with ProcessPoolExecutor(args.workers,initializer=score_init,initargs=(args.evidence,)) as pool:
        scored=list(pool.map(score,[(p,a) for p,a,_,_ in records],chunksize=4))
    for name,r,s in (("iid",records[:count],scored[:count]),("stress",records[count:],scored[count:])):
        table=aggregate(r,s)
        result[name]=dict(local=local(r,edits),closed_loop=table,drift=report_drift(table,len(r)))
    print(json.dumps(result,sort_keys=True,indent=2,allow_nan=False))


if __name__=="__main__":
    main()
