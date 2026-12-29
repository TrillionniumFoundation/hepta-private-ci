"""Freeze before opening the screen. Only one fixed candidate."""
from argparse import ArgumentParser
from contextlib import ExitStack
import json
from pathlib import Path
import tempfile
from time import monotonic

import numpy as np
from .environment import cohort,need,T,DEN,FAMILIES,DELAYS
from .policy import Compact
from .physical import Dense,Journal,FullWidth,Readout,bases,sha
from ..generation_20261228.birth import BASE
from ..native24_mapping_20261228.continuous import program

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]/"research/hcsn_reprice_20261228"
SEEDS = {"screen":(51228201,3,12),"validation":(51228202,3,12),"heldout":(51228203,4,16)}
CONTROLS = ("compact","priced","ema","beta","change","fixed_share")
ARMS = CONTROLS+("child","frozen","external","physical")
LOCK = ROOT/"freeze.json"


def encode(data):
    return (json.dumps(data,indent=1,sort_keys=True,allow_nan=False)+"\n").encode()


def freeze():
    from . import environment,physical,policy
    from ..generation_20261228 import actor,birth
    from ..renewal_evidence_20261228 import program as law,runtime,closed_loop
    from ..native24_mapping_20261228 import continuous
    from ..direct_stem_20261227 import program as direct
    from ..direct_stem_20261227.upstream import config
    from ..foundation_20261227 import artifacts
    files = [HERE/"__init__.py",Path(__file__),ROOT/"FREEZE.md"]
    files += [Path(m.__file__) for m in (environment,physical,policy,actor,birth,law,runtime,
                                        closed_loop,continuous,direct,config,artifacts)]
    return encode(dict(seeds=SEEDS,arms=ARMS,base=BASE,hia=sha(program()),
                       files={"/".join(f.parts[-3:]):sha(f.read_bytes()) for f in files}))


def save(path,data):
    with path.open("xb") as fp:
        fp.write(data)
    return sha(data)


def rollout(scene,agent):
    n = len(scene.lag)
    actions = np.empty((n,T),dtype="i1")
    for step in range(T):
        frame = scene.frame(step,actions[:,:step])
        score = agent.step(frame)
        need(score.shape==(n,4) and np.isfinite(score).all(),"actor")
        legal = frame[2]
        scores = np.where(legal,score,-np.inf)
        actions[:,step] = np.argmax(np.column_stack([np.zeros(n),scores]),axis=1)
    return actions


def advantage(scene,delta):
    n = len(delta)
    strata = delta.reshape(scene.families,len(DELAYS),-1)
    div = T*DEN
    def mean(x):
        return int(x.sum())/(x.size*div)
    leave = int(delta.sum())-int(delta.max())
    return dict(per_tick=mean(delta),sum_units=int(delta.sum()),worst_loo=leave/((n-1)*div),
                worlds=[int((delta>0).sum()),int((delta==0).sum()),int((delta<0).sum())],
                families={k:mean(row) for k,row in zip(FAMILIES[:scene.families],strata,strict=True)},
                delay={k:mean(strata[:,i]) for i,k in enumerate(DELAYS)},
                robust=bool(leave>0 and (strata.sum(axis=(1,2))>=0).all()
                            and (strata.sum(axis=(0,2))>=0).all()))


def panel(label,folder,timing,model=None,core=None):
    check = LOCK.read_bytes()
    need(freeze()==check,"source mismatch")
    scene = cohort(*SEEDS[label])
    screen = label=="screen"
    n = len(scene.lag)
    values,records,metrics = {},{},{}
    for kind in (CONTROLS+("child",) if screen else ARMS):
        if kind=="physical":
            journal = Journal(folder/label,bases(model),core)
        start = monotonic()
        if kind in ("physical","external","frozen"):
            policy = Dense(model,kind,n,journal if kind=="physical" else None)
        else:
            policy = Compact(kind,n)
        moves = rollout(scene,policy)
        timing[kind] = monotonic()-start
        records[kind] = moves
        values[kind],metrics[kind] = scene.score(moves)
        if kind=="physical":
            metrics[kind].update(max_same_prefix_gap=policy.max_gap,material=journal.receipt())
        metrics[kind]["hash"] = sha(moves.tobytes())
    candidate = "child" if screen else "physical"
    gaps = {}
    for kind in values:
        if kind!=candidate:
            gaps[kind] = advantage(scene,values[candidate]-values[kind])
            gaps[kind]["changed"] = int((records[candidate]!=records[kind]).sum())
    if screen:
        passed = all(gaps[k]["worst_loo"]>0 for k in ("compact","priced"))
        unique = None
    else:
        passed = all(gaps[k]["robust"] for k in CONTROLS+("frozen",))
        unique = passed and all(gaps[k]["robust"] for k in ("external","child"))
    digits = {key:["".join(map(str,row)) for row in arr] for key,arr in records.items()}
    sig = save(folder/(label+"_moves.json"),encode(digits))
    data = dict(arms=metrics,paired=gaps,passed=passed,unique=unique,
                actions=sig,worlds=n,seed=SEEDS[label][0],label=label)
    save(folder/(label+".json"),encode(data))
    need(LOCK.read_bytes()==freeze()==check,"changed source")
    print(label,passed,unique,{k:round(v["per_tick"],7) for k,v in metrics.items()},flush=True)
    return data


def run(models,output):
    need(LOCK.read_bytes()==freeze(),"unfrozen")
    output.mkdir(exist_ok=False,parents=True)
    timing = {}
    result = dict(protocol=sha(freeze()),current="initial",approved=False)
    screened = panel("screen",output,timing.setdefault("screen",{}))
    result["screened"] = screened["passed"]
    if result["screened"]:
        with ExitStack() as stack:
            core = Readout(stack.enter_context(tempfile.TemporaryDirectory(prefix="reprice-")))
            model = stack.enter_context(FullWidth(models/"0.1B"))
            model.initialize()
            base = bases(model)
            identity = save(output/"initial.bin",base.tobytes())
            result.update(hia=core.build,initial=identity)
            for label in ("validation","heldout"):
                data = panel(label,output,timing.setdefault(label,{}),model,core)
                result[label] = {k:data[k] for k in ("passed","unique")}
            result["approved"] = all(result[k]["unique"] for k in ("validation","heldout"))
            # Each outcome always tears down temporary per-session heads.
            if result["approved"]:
                result["current"] = "candidate"
            original = (output/"initial.bin").read_bytes()
            need(sha(original)==identity,"initial read back")
            if not result["approved"]:
                save(output/"active.bin",original)
                active = (output/"active.bin").read_bytes()
                need(sha(active)==identity==sha(bases(model).tobytes()),"teardown")
                result["restored"] = sha(active)
    save(output/"summary.json",encode(result))
    save(output/"timing.json",encode(timing))


if __name__=="__main__":
    p = ArgumentParser()
    p.add_argument("--freeze",action="store_true")
    p.add_argument("--models",type=Path)
    p.add_argument("--out",type=Path)
    a = p.parse_args()
    if a.freeze:
        need(a.models is None and a.out is None,"freeze separately")
        print(save(LOCK,freeze()))
    else:
        need(a.models is not None and a.out is not None,"paths")
        run(a.models,a.out)
