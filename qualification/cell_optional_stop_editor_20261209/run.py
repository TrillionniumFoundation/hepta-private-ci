from collections import Counter
from pathlib import Path
import gzip
import hashlib
import json
import resource
import sys
import time
import traceback

import ops
from ops import PLAN,SEED,STARTS,Task,adapt,charged,data_rng,live,mapped,np,plain,sha,tapes
from value import J,evaluate,matrices

ROOT=Path(__file__).resolve().parent
POLICIES=[("fixed",h) for h in range(4)]+[("dynamic",m) for m in range(64)]
ROLES=PLAN["deployment_roles"]

def select(values):
    low=min(values)
    return next(i for i,v in enumerate(values) if v<=low+1.e-12)

def table_cases(part,counts):
    prefix="calibration" if part=="calibration" else "confirmation"
    for seed in PLAN[prefix+"_seeds"]:
        for fam in PLAN[prefix+"_families"]:
            for r in PLAN[prefix+"_residuals"]:
                yield Task(part,seed,fam,r,counts)

def cal(out,trans):
    counts=out["calibration_counters"]=Counter()
    rows=out["calibration_tables"]=[]
    scores=np.zeros((25,68));n=0
    for task in table_cases("calibration",counts):
        trials=ops.unscored_table(task,counts);task.seal_choices()
        tab=ops.table_after_seal(task,trials,counts);rows.append([task.identity,tab])
        for e in range(25):scores[e]+=J(evaluate(tab,trans,e,POLICIES)).mean(axis=0)
        n+=1
    assert n==16 and counts["fits"]==400
    scores/=n
    common=select(scores[SEED,4:].tolist())
    fixed=select(scores[SEED,:4].tolist())
    idx=select(scores[:,:4].reshape(-1).tolist());best_fixed=divmod(idx,4)
    idx=select(scores[:,4:].reshape(-1).tolist());best_gate=divmod(idx,64)
    out["calibration_score_matrix"]=scores.tolist()
    out["calibration_score_sha"]=hashlib.sha256(scores.astype("<f8").tobytes()).hexdigest()
    out["calibration_choices_J"]=[float(scores[SEED,4+common]),float(scores[SEED,fixed]),
        float(scores[best_fixed]),float(scores[best_gate[0],4+best_gate[1]])]
    return dict(common_gate=common,seed_fixed_h=fixed,best_grid_fixed=best_fixed,best_grid_gate=best_gate)

def options(arm,inc,lineage,gen):
    draw=data_rng("new-reproductive-tape",lineage,gen)
    ts=[ops.base.draw_tape(draw) for _ in range(2)]
    own=inc if arm=="recursive" else SEED
    if arm=="ordinary":
        pool=[i for i in range(25) if i!=inc]
        draw=data_rng("ordinary-two-global",lineage,gen)
        children=[int(x) for x in draw.choice(pool,size=2,replace=False)]
    else:children=[mapped(own,inc,t) for t in ts]
    assert all(e!=inc for e in children)
    return (children if gen==0 else [inc,*children]),(None if arm=="ordinary" else own),ts

def train(out):
    trans=matrices()
    decisions=cal(out,trans)
    counts=out["generation_counters"]=Counter()
    tape_audit=out["generation_log"]=[]
    all_history=[]
    arms=("recursive","ancestry","ordinary")
    for li,lineage in enumerate(PLAN["lineage_seeds"]):
        parent={arm:SEED for arm in arms}
        history=[]
        for gen in range(3):
            offered={arm:options(arm,parent[arm],lineage,gen) for arm in arms}
            results={arm:[[] for _ in offered[arm][0]] for arm in arms}
            for ci,r in enumerate(PLAN["calibration_residuals"]):
                task=Task("generation",30000+li*100+gen*10+ci,
                          PLAN["calibration_families"][(li+gen+ci)%2],r,counts)
                pending=[]
                for start in STARTS:
                    draw=tapes("generation",lineage,task.identity,start)
                    for arm in arms:
                        for ix,e in enumerate(offered[arm][0]):
                            trial,log=live(task,e,("dynamic",decisions["common_gate"]),start,draw,counts)
                            pending.append((arm,ix,trial,log))
                task.seal_choices()
                for arm,ix,trial,log in pending:
                    mse,_,_=task.score(trial,counts)
                    results[arm][ix].append(charged(log,mse))
            item={}
            for arm in arms:
                opts,proposer,ts=offered[arm]
                score=[sum(v)/len(v) for v in results[arm]]
                k=select(score)
                item[arm]=dict(parent=parent[arm],proposer=proposer,options=opts,
                               tape=None if arm=="ordinary" else ts,utilities=results[arm],selected=k,
                               inherited_editor=opts[k])
                parent[arm]=opts[k]
            assert gen!=0 or parent["recursive"]==parent["ancestry"]!=SEED
            history.append(parent.copy())
            tape_audit.append([li,gen,item])
        all_history.append(history)
    assert counts["live_episodes"]==384 and counts["prior_fits"]==24
    deployment=dict(schema="finite.stop.birth.immutable.v1",source=source_id(),
                    plan=sha(PLAN),selection=decisions,lineages=all_history)
    Path("deployment.json").write_bytes(plain(deployment))
    out["frozen_deployment"]=deployment

def source_id():
    return sha({n:hashlib.sha256((ROOT/n).read_bytes()).hexdigest()
                for n in ("run.py","ops.py","value.py","original.py","STOP_PLAN.json","PLAN.json")})

def controllers(sel,h):
    fixed=("fixed",sel["seed_fixed_h"]);gate=("dynamic",sel["common_gate"])
    bfe,bfh=sel["best_grid_fixed"];bge,bgm=sel["best_grid_gate"]
    return [(SEED,("fixed",0)),(SEED,fixed),(SEED,gate),(h["recursive"],fixed),(h["recursive"],gate),
            (h["ancestry"],gate),(h["ordinary"],gate),(bfe,("fixed",bfh)),(bge,("dynamic",bgm)),
            (SEED,("dynamic",43))]  # both entry bits and last-accepted at depths 1 and 2.

def confirm(out):
    envelope=json.loads(Path("deployment.json").read_bytes())
    assert set(envelope)=={"schema","source","plan","selection","lineages"} and envelope["source"]==source_id() and envelope["plan"]==sha(PLAN)
    out["deployment_sha"]=sha(envelope)
    counts=out["confirm_counters"]=Counter()
    table_counts=out["confirm_table_counters"]=Counter()
    blocks=out["blocks"]=[]
    raw_tapes=out["tapes"]=[]
    tabs=out["tables"]=[]
    integrated=out["integrated"]=[]
    trans=matrices()
    stream=hashlib.sha256()
    for ci,task in enumerate(table_cases("confirmation",counts)):
        pending=[]
        for li,lineage in enumerate(PLAN["lineage_seeds"]):
            choices=controllers(envelope["selection"],envelope["lineages"][li][-1])
            for si,start in enumerate(STARTS):
                draw=tapes("confirmation",lineage,task.identity,start)
                raw_tapes.append([ci,li,si,draw])
                for ri,(editor,gate) in enumerate(choices):
                    trial,log=live(task,editor,gate,start,draw,counts)
                    pending.append((li,si,ri,editor,gate,trial,log))
        trials=ops.unscored_table(task,table_counts)
        task.seal_choices()
        tab=ops.table_after_seal(task,trials,table_counts)
        tabs.append([task.identity,tab])
        marginal={}
        for li,si,ri,editor,gate,trial,log in pending:
            mse,_,digest=task.score(trial,counts)
            assert mse==tab[trial.code][3] and digest==tab[trial.code][6]
            stream.update(plain([ci,li,si,ri,trial.code,mse,digest,log[2:7]])+b"\n")
            if (editor,gate) not in marginal:
                marginal[editor,gate]=evaluate(tab,trans,editor,[gate])[:,0,:].tolist()
            # Real repeated episodes are executed above. Deduplicate only at storage.
            blocks.append([ci,li,si,ri,editor,gate[0]=="dynamic",gate[1],log])
            integrated.append(marginal[editor,gate][si])
    out["live_score_stream_sha256"]=stream.hexdigest()
    assert counts["live_episodes"]==2560 and counts["prior_fits"]==32 and table_counts["fits"]==800

def run(phase):
    started=time.monotonic_ns();cpu=time.process_time_ns();out=dict(ok=False,phase=phase,numpy=np.__version__,python=sys.version)
    try:
        assert np.__version__=="2.1.3"
        (train if phase=="development" else confirm)(out)
        out["ok"]=True
    except Exception:
        out["error"]=traceback.format_exc()
    out.update(wall_ns=time.monotonic_ns()-started,cpu_ns=time.process_time_ns()-cpu,
               maxrss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    packet=gzip.compress(plain(out),compresslevel=9,mtime=0)
    if len(packet)>PLAN["bounds"]["per_packet_bytes_max"]:raise ValueError("frozen evidence cap")
    (Path(sys.argv[2])/("stop-"+phase+".json.gz")).write_bytes(packet)
    print(json.dumps(dict(ok=out["ok"],phase=phase,bytes=len(packet),failure=out.get("error","")[-600:])),flush=True)
    return int(not out["ok"])

if __name__=="__main__":sys.exit(run(sys.argv[1]))
