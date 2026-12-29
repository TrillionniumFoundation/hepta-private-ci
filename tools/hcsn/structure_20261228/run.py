"""One fixed intervention, no tuning, no live ledger or real-world reward claims."""
from argparse import ArgumentParser
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic

import numpy as np
from .control import Cheap
from .ordered import graph,digest,Native,check
from .stem import FullWidth,Readout,original,write,Agent
from .tasks import T,NAMES,TIMES,SCALE,latent
from ..generation_20261228.birth import BASE
from ..native24_mapping_20261228.continuous import program

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]/"research/hcsn_structure_20261228"
LOCK = ROOT/"freeze.json"
PANELS = {"validation":(61228401,4,6),"heldout":(61228402,6,8)}
PER_LANE = ("compact","ema","beta","change","independent")
GRAPH = ("static","ordered","float_bayes","compact_mix")
FULL = ("frozen","priced","readonly","physical")
ARMS = PER_LANE+GRAPH+FULL
TIERS = {"lane":PER_LANE+FULL[:2],"topology":GRAPH,"placement":("readonly",)}


def encode(data):
    return (json.dumps(data,indent=1,sort_keys=True,allow_nan=False)+"\n").encode()


def freeze():
    from . import control,ordered,proof,stem,tasks
    from ..generation_20261228 import actor,birth
    from ..renewal_evidence_20261228 import program as law,runtime,closed_loop
    from ..native24_mapping_20261228 import continuous
    from ..direct_stem_20261227 import program as direct
    from ..direct_stem_20261227.upstream import config
    from ..foundation_20261227 import artifacts
    from ..reprice_20261228 import policy,environment
    files = [HERE/"__init__.py",HERE/"ordered.hepta",Path(__file__),ROOT/"FREEZE.md",ROOT/"proof.json"]
    files += [Path(m.__file__) for m in (control,ordered,proof,stem,tasks,actor,birth,law,runtime,
                                        closed_loop,continuous,direct,config,artifacts,policy,environment)]
    return encode(dict(panels=PANELS,tiers=TIERS,arms=ARMS,base=BASE,hia=digest(program()),
                       graph=digest(graph().tobytes()),
                       files={"/".join(f.parts[-3:]):digest(f.read_bytes()) for f in files}))


def save(path,data):
    with path.open("xb") as f:
        f.write(data)
    check(path.read_bytes()==data,"save")
    return digest(data)


def rollout(scene,agent):
    n = len(scene.delay)
    actions = np.empty((n,T),dtype="i1")
    for t in range(T):
        frame = scene.frame(actions[:,:t])
        score = agent.score(frame)
        check(score.shape==(n,4) and np.isfinite(score).all(),"score")
        actions[:,t] = np.argmax(np.column_stack((np.zeros(n),np.where(frame[-1],score,-np.inf))),axis=1)
    return actions


def compare(delta,k):
    groups = delta.reshape(k,len(TIMES),-1)
    family = groups.sum(axis=(1,2))
    lags = groups.sum(axis=(0,2))
    leave = int(delta.sum()-delta.max())
    def mean(x):
        return int(x.sum())/(x.size*T*SCALE)
    return dict(per_tick=mean(delta),worst_loo=leave/((len(delta)-1)*T*SCALE),
                wins=int((delta>0).sum()),losses=int((delta<0).sum()),ties=int((delta==0).sum()),
                family={name:mean(group) for name,group in zip(NAMES[:k],groups,strict=True)},
                delay={name:mean(groups[:,j]) for j,name in enumerate(TIMES)},
                matched=mean(groups[:3]),mismatched=mean(groups[3:]),
                robust=bool(leave>0 and (family>0).all() and (lags>0).all()))


def panel(label,out,model,kernel,timing,sha):
    check(LOCK.read_bytes()==freeze(),"source drift")
    seed,k,r = PANELS[label]
    scene = latent(seed,k,r)
    n = len(scene.delay)
    metrics,actions,nets = {},{},{}
    head,code = (out/"active.f32").read_bytes(),(out/"active.i64").read_bytes()
    check(digest(head)==sha["edited"] and digest(code)==sha["graph"],"reread")
    weights = np.frombuffer(head,dtype="<f4").reshape(3,4,1029)
    parameters = np.frombuffer(code,dtype="<i8")
    start_words = kernel.words
    for kind in ARMS:
        start = monotonic()
        if kind in FULL:
            policy = Agent(model,n,kind,weights,kernel,parameters)
        else:
            policy = Cheap(n,kind)
        actions[kind] = rollout(scene,policy)
        timing[kind] = monotonic()-start
        nets[kind],metrics[kind] = scene.utility(actions[kind])
        metrics[kind]["actions_sha256"] = digest(actions[kind].tobytes())
        if kind=="physical":
            metrics[kind]["same_prefix_max_abs"] = policy.peak
            metrics[kind]["verified_native_words"] = kernel.words-start_words
    paired = {}
    for kind in ARMS[:-1]:
        paired[kind] = compare(nets["physical"]-nets[kind],k)
        paired[kind]["changed"] = int((actions["physical"]!=actions[kind]).sum())
    passed = {tier:all(paired[name]["robust"] for name in names) for tier,names in TIERS.items()}
    digits = {kind:["".join(map(str,row)) for row in moves] for kind,moves in actions.items()}
    archive = dict(actions=digits,net_q16={kind:value.tolist() for kind,value in nets.items()})
    raw = save(out/(label+"_moves.json"),encode(archive))
    data = dict(panel=label,worlds=n,seed=seed,records=raw,arms=metrics,paired=paired,passed=passed)
    save(out/(label+".json"),encode(data))
    check(LOCK.read_bytes()==freeze(),"source drift")
    print(label,passed,{k:round(v["net"],7) for k,v in metrics.items()},flush=True)
    return passed


def restore(out,model,sha):
    raw = (out/"original.f32").read_bytes()
    check(digest(raw)==sha["original"] and raw==original(model).tobytes(),"parent")
    for suffix in ("f32","i64"):
        (out/("active."+suffix)).unlink()
    save(out/"active.f32",raw)
    active = (out/"active.f32").read_bytes()
    check(active==raw and not (out/"active.i64").exists(),"restoration")
    return digest(active)


def run(models,out):
    check(LOCK.read_bytes()==freeze(),"unfrozen")
    out.mkdir(exist_ok=False,parents=True)
    with TemporaryDirectory(prefix="structure-") as tmp, FullWidth(models/"0.1B") as model:
        model.initialize()
        core,kernel = Readout(tmp),Native(tmp)
        base = original(model)
        edited = write(core,base)
        sha = {key:save(out/file,data.tobytes()) for key,file,data in
               (("original","original.f32",base),("edited","edited.f32",edited),("graph","graph.i64",graph()))}
        save(out/"active.f32",(out/"edited.f32").read_bytes())
        save(out/"active.i64",(out/"graph.i64").read_bytes())
        timing = {}
        result = dict(protocol=digest(freeze()),parameters=sha,editor=core.build,ordered=kernel.info,
                      approved=False,base=model.identity)
        try:
            for label in PANELS:
                result[label] = panel(label,out,model,kernel,timing.setdefault(label,{}),sha)
            result["approved"] = all(all(result[k].values()) for k in PANELS)
        finally:
            if not result["approved"]:
                result["restored"] = restore(out,model,sha)
        save(out/"summary.json",encode(result))
        save(out/"timing.json",encode(timing))


if __name__=="__main__":
    p = ArgumentParser()
    p.add_argument("--freeze",action="store_true")
    p.add_argument("--models",type=Path)
    p.add_argument("--out",type=Path)
    a = p.parse_args()
    if a.freeze:
        check(a.models is None and a.out is None,"freeze separately")
        print(save(LOCK,freeze()))
    else:
        check(a.models is not None and a.out is not None,"paths")
        run(a.models,a.out)
