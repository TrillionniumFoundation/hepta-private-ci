"""Prospective four-generation experiment. Freeze before starting any scheduled trial."""
from argparse import ArgumentParser
from io import BytesIO
import json
from pathlib import Path
import subprocess
import sys
from time import perf_counter,process_time

import numpy as np

from .actor import FullWidth
from .birth import BASE,agreement,digest,need,pack,read,unpack
from .simulate import run
from .world import T,compare,diagnostics,gate,observations,raw,world
from ..renewal_evidence_20261228 import closed_loop,program,runtime
from ..direct_stem_20261227 import program as direct
from ..direct_stem_20261227.upstream import config
from ..foundation_20261227 import artifacts

HERE = Path(__file__).resolve().parent
RESEARCH = HERE.parents[2]/"research/hcsn_generation_20261228"
LOCK = RESEARCH/"freeze.json"
PLAN = ((81262701,81262801),(81262702,81262802),(81262703,81262803),(81262704,81262804))
FINAL = (81262911,192)
SOURCE,VALID,PREFIX = 24,96,24
ARMS = ("physical","frozen","external","compact_child","compact","compact_bonus","ema","beta")


def encode(obj):
    return (json.dumps(obj,ensure_ascii=False,sort_keys=True,indent=1,allow_nan=False)+"\n").encode()


def frozen():
    files = [HERE/(n+".py") for n in ("__init__","actor","birth","world","simulate","experiment")]
    files += [Path(m.__file__) for m in (closed_loop,program,runtime,direct,config,artifacts)]
    files += [RESEARCH/"FREEZE.md"]
    return encode(dict(model=BASE,plan=PLAN,source=SOURCE,validation=VALID,prefix=PREFIX,final=FINAL,
                       arms=ARMS,sha256={"/".join(f.parts[-3:]):digest(f.read_bytes()) for f in files}))


def write(path,blob):
    with path.open("xb") as f:
        f.write(blob)
    return digest(blob)


def restore(path,identity):
    return pack(*read(path,identity))


def isolated(parent,basis,actions,hits):
    request = BytesIO()
    np.savez(request,parent=np.frombuffer(parent,dtype="u1"),basis=basis,actions=actions,hits=hits)
    child = subprocess.run([sys.executable,"-B","-m",__package__+".birth"],
                           input=request.getvalue(),capture_output=True,check=True).stdout
    unpack(child)
    return child


def compact_summary(a,b):
    item = compare(a,b)
    item["world_delta_sha256"] = digest(encode(item.pop("raw_delta_per_world")))
    return item


def timed(timings,name,fn,*args):
    start,clock = perf_counter(),process_time()
    result = fn(*args)
    timings[name] = dict(seconds=perf_counter()-start,process_cpu_seconds=process_time()-clock)
    return result


def install(root,model,iteration,link,schedule,timing):
    group = root/("g"+str(iteration))
    group.mkdir()
    parent = restore(root/f"committed_{iteration-1}.f32",link)
    history = world(schedule[0],SOURCE)
    actions,history_trace,_ = timed(timing,"observe",run,model,parent,history,"physical",PREFIX)
    hits = observations(tuple(x[:,:PREFIX] for x in history),actions)
    active,same,pairs = agreement(actions,hits)
    np.save(group/"feedback.npy",np.stack([actions,hits]),allow_pickle=False)
    blob = timed(timing,"spawn",isolated,parent,model.directions,actions,hits)
    child_id = write(group/"proposed.f32",blob)
    child = restore(group/"proposed.f32",child_id)
    # Only now is the separate acceptance world generated.
    trial = world(schedule[1],VALID)
    scores = {}
    traces = {}
    for arm,point in (("old",parent),("new",child)):
        moves,trace,_ = timed(timing,arm,run,model,point,trial,"physical")
        np.save(group/(arm+".npy"),moves,allow_pickle=False)
        scores[arm] = raw(trial,moves)
        traces[arm] = dict(choices=digest(moves.tobytes()),readouts=trace)
    accepted = gate(scores["old"],scores["new"])
    deployed = child if accepted else parent
    state_id = write(root/f"committed_{iteration}.f32",deployed)
    old,prior = unpack(parent)
    new,after = unpack(child)
    fast,slow = after.astype(float)-prior
    mem,learn = model.directions.astype(float)
    delta = fast*learn+(fast+slow)*mem
    before = new.astype(float)-old
    err = abs(before-delta).max()
    need(err<2.e-7 and state_id==(child_id if accepted else link),"write consistency")
    row = dict(generation=iteration,ancestor=link,proposal=child_id,committed=state_id,accepted=accepted,
               history_readouts=history_trace,feedback_sha256=digest(np.stack([actions,hits]).tobytes()),
               observed=active,repeated_pairs=pairs,equal_pairs=same,
               coefficients_before=prior.tolist(),coefficients_after=after.tolist(),
               changed_scalars=[int(np.count_nonzero(r)) for r in before],max_roundoff=float(err),
               traces=traces,versus_parent=compact_summary(scores["new"],scores["old"]))
    write(group/"receipt.json",encode(row))
    return row


def final(root,model,link,timing):
    deployed = restore(root/f"committed_{len(PLAN)}.f32",link)
    cohort = world(*FINAL)
    summary,records,scores,initial = {},{},{},{}
    for arm in ARMS:
        blob = model.base if arm=="frozen" else deployed
        mode = "physical" if arm=="frozen" else arm
        moves,trace,first = timed(timing,arm,run,model,blob,cohort,mode,T)
        np.save(root/(arm+".npy"),moves,allow_pickle=False)
        records[arm] = moves
        initial[arm] = first
        scores[arm] = raw(cohort,moves)
        summary[arm] = dict(readouts=trace,choices=digest(moves.tobytes()),
                            metrics=diagnostics(cohort,moves))
    paired = {}
    for arm in ARMS[1:]:
        gap = compact_summary(scores["physical"],scores[arm])
        gap["choice_differences"] = int(np.count_nonzero(records["physical"]!=records[arm]))
        gap["first_step_max_abs"] = float(abs(initial["physical"]-initial[arm]).max())
        paired[arm] = gap
    verdict = all(v["worst_single_omission"]>0 and min(v["by_family"].values())>=0
                  for v in paired.values())
    return dict(committed=link,arms=summary,physical_minus=paired,exclusive_final_pass=verdict)


def experiment(checkpoint,root):
    pin = LOCK.read_bytes()
    need(pin==frozen(),"protocol mismatch")
    root.mkdir(parents=True,exist_ok=False)
    timings = {}
    start = perf_counter()
    with FullWidth(checkpoint) as model:
        model.initialize()
        timings["startup_seconds"] = perf_counter()-start
        link = write(root/"committed_0.f32",model.base)
        results = []
        for j,schedule in enumerate(PLAN,1):
            need(frozen()==pin,"changed source")
            row = install(root,model,j,link,schedule,timings.setdefault(str(j),{}))
            results.append(row)
            link = row["committed"]
            print(j,"accepted",row["accepted"],"gain",row["versus_parent"]["per_tick"],flush=True)
        need(frozen()==pin,"changed source")
        test = final(root,model,link,timings.setdefault("final",{}))
    need(frozen()==LOCK.read_bytes()==pin,"changed protocol")
    data = dict(freeze_sha256=digest(pin),model=BASE,generations=results,final=test)
    write(root/"results.json",encode(data))
    write(root/"timing.json",encode(dict(timing=timings,numpy=np.__version__,python=sys.version)))
    print("exclusive final",test["exclusive_final_pass"],digest(encode(data)),flush=True)


if __name__=="__main__":
    p = ArgumentParser()
    p.add_argument("--freeze",action="store_true")
    p.add_argument("--model",type=Path)
    p.add_argument("--out",type=Path)
    a = p.parse_args()
    if a.freeze:
        need(a.model is None and a.out is None,"freeze separately")
        print(write(LOCK,frozen()))
    else:
        need(a.model is not None and a.out is not None,"model and output required")
        experiment(a.model,a.out)
