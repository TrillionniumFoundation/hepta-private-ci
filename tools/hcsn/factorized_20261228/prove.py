"""Direct physical comparisons. Original, local edit, address probes and a 24-step session."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

from .engine import FAMILIES,PINS,RESEARCH,digest,linear,need,prepare,scan
from ..internal_edit_20261228.local import Local
from ..renewal_evidence_20261228.closed_loop import Resident
from ..renewal_evidence_20261228.program import encode
from ..renewal_evidence_20261228.session import load_policy
from ..online_cell_20261228.replay import inputs
from ..projection40_20261228.session40 import PINS as SESSIONS

DEST = RESEARCH/"hcsn_factorized_20261228"
ONLINE = RESEARCH/"hcsn_online_cell_20261228"
BASE = RESEARCH/"hcsn_evidence_20261228"
TOL = 2.e-5


def err(a,b):
    need(a.shape==b.shape and np.isfinite(a).all() and np.isfinite(b).all(),"arrays")
    return float(np.max(np.abs(a.astype(float)-b)))


def choice(x,heads):
    legal = x[...,12:16].astype(bool)&(heads["VERIFY"]>0)
    score = np.where(legal,heads["ACT"],-np.inf)
    return np.argmax(np.concatenate([np.zeros_like(score[...,:1]),score],axis=-1),axis=-1)


def compare(x,h,y,state,other,engine):
    g,z,t = other
    mixed = engine.projected(g)
    dense = choice(x,y)
    scores = {k:err(y[k],z[k]) for k in FAMILIES}
    via40 = {k:err(y[k],mixed[k]) for k in FAMILIES}
    values = dict(rows=int(np.prod(x.shape[:2])), hidden=err(h,g),
                  state=err(np.asarray(state),np.asarray(t)),heads=scores,
                  projected40=via40,
                  changed=int(np.sum(dense!=choice(x,z))),
                  changed40=int(np.sum(dense!=choice(x,mixed))),
                  lead_sha256=digest(dense.astype("i1")))
    need(max(max(scores.values()),max(via40.values()),values["hidden"],values["state"])<TOL,
         "trajectory discrepancy")
    return values


def key_reference(model,h):
    # Same dense layers applied to a state containing one installed address.
    terminal = []
    for j in range(model.cfg.layers):
        z = h/np.sqrt((h*h).mean(axis=-1,keepdims=True)+model.cfg.rms_eps)
        d,t,g = [linear(z,*model.pair(f"blocks.{j}."+n)) for n in ("drive","time","gate")]
        out,state = scan(d,t)
        terminal.append(state)
        h += model.cfg.effective_residual_scale*linear(out/(1+np.exp(-g)),
                                                        *model.pair(f"blocks.{j}.out"))
    return h,{k:linear(h,*model.pair("heads."+k)) for k in FAMILIES},terminal


def session(model, engine, bundle, size):
    pinned = json.loads((BASE/"session"/(size+".json")).read_bytes())
    file = (bundle/"session"/(size+"-request.json")).read_bytes()
    need(sha256(file).hexdigest()==SESSIONS[size][0],"session request")
    values = np.asarray(json.loads(file)["events"],dtype="<f4")
    event = encode(*np.split(values[None],4,axis=-1))
    patch = load_policy(model,bundle/"transfer"/size/"sequential.npz",pinned["patch"])
    data = []
    a = b = None
    for i,(start,stop) in enumerate(((0,6),(6,18),(18,24))):
        x = event[:,start:stop]
        h,y,a = model.forward(x,a)
        g,z,b = engine.forward(x,b)
        # Compare unpatched all heads including analytical forty-mode path.
        report = compare(x,h,y,a,(g,z,b),engine)
        initial = choice(x,y)
        if i==1:
            for k,params in patch.items():
                y[k] = linear(h,*params)
                z[k] = linear(g,*params)
        report.update(start=start,stop=stop,patched=i==1,
                      live_action_changes=int((choice(x,y)!=choice(x,z)).sum()),
                      edited_max=max(err(y[k],z[k]) for k in FAMILIES),
                      edit_effect=int((initial!=choice(x,y)).sum()))
        need(report["edited_max"]<TOL and report["live_action_changes"]==0,"session mismatch")
        data.append(report)
    return data


def probes(model,engine,base):
    keys = np.arange(765)
    actual,decoded,_ = Local.probe(model,keys)
    scores,computed,_ = engine.probe(keys)
    plain,blank,_ = base.probe(keys)
    need(err(actual,scores)<TOL and np.array_equal(decoded,computed)
         and not computed[733:].any() and not blank.any(), "probe failure")
    # The 16 nonzero addresses span the whole lexicon in index order.
    subset = np.linspace(0,732,16,dtype=int)
    x = np.zeros((len(subset),1,32),np.float32)
    x[:,:,4:8] = 1
    dense = key_reference(model,engine.input_hidden(x,subset))
    expanded = engine.forward(x,keys=subset)
    basic = base.forward(x,keys=subset)
    return dict(rows=len(keys),known=733,empty=32,wrong_before=int((blank!=decoded).any(1).sum()),
                mismatched_levels=int((decoded!=computed).sum()),peak_response_error=err(actual,scores),
                nonzero_counts=[int(np.count_nonzero(a)) for a in (blank,decoded,computed)],
                peak_edit_response=err(scores,plain),reads_sha256=digest(computed),
                address_ids=subset.tolist(),address_run=compare(x,*dense,expanded,engine),
                addressed_hidden_change=err(expanded[0],basic[0]),
                addressed_seven_head_change={k:err(expanded[1][k],basic[1][k]) for k in FAMILIES})


def op_error(model,engine):
    rng = np.random.default_rng(8836)
    x = rng.uniform(-1.,1.,(7,1,32)).astype("<f4")
    h = linear(x,*model.pair("input_projection"))
    rms = np.sqrt(np.mean(h*h,axis=-1,keepdims=True)+model.cfg.rms_eps)
    direct = [linear(h/rms,*model.pair("blocks.0."+k)) for k in ("drive","time","gate")]
    first = list(zip(direct,engine.folded_first(x,rms)))
    history = []
    # Independent inputs for each layer, to expose operator errors away from event modes.
    for j in range(model.cfg.layers):
        z = rng.standard_normal((7,1,model.cfg.width)).astype("<f4")
        ref = [linear(z,*model.pair(f"blocks.{j}."+k)) for k in ("drive","time","gate","out")]
        obs = [*engine.affines(z,j),engine.out(z)]
        history.append([err(a,b) for a,b in zip(ref,obs)])
    need(max(map(max,history))<1.e-4 and all(err(a,b)<1.e-4 for a,b in first), "operator error")
    return dict(rows_per_layer=7,layers=len(history),order=["drive","time","gate","out"],
                max_errors=np.max(history,axis=0).tolist(), first_folded=[err(a,b) for a,b in first],
                first_folded_unequal_scalars=[int((a!=b).sum()) for a,b in first])


def physical(models,drives,bundle,size):
    panel = json.loads((ONLINE/"panel.json").read_bytes())
    index = next(i for i,v in enumerate(panel) if len(v["y"])==128 and len(set(v["y"]))>1)
    x = inputs(panel)[index:index+1]
    with Resident(models/size) as model:
        model.load()
        base = prepare(size,model)
        amended = prepare(size,model,drives)
        result = dict(size=size,parent=model.identity,base=base.identity,amended=amended.identity,
                      stream=index,workflow=panel[index]["workflow"],inputs=digest(x))
        result["base_session"] = session(model,base,bundle,size)
        result["base_stream"] = compare(x,*model.forward(x),base.forward(x),base)
        updated = np.load(drives/size/"drive_00.npy",allow_pickle=False)
        doc = (drives/size/"body.json").read_bytes()
        need(sha256(doc).hexdigest()==PINS[size]["manifest"], "drive reference")
        need(updated.shape==(model.cfg.width,model.cfg.width) and updated.dtype==np.float32 and
             digest(updated)==json.loads(doc)["edited"][0]["post"],"installed physical matrix")
        model.saved["blocks.0.drive.weight"] = updated
        model.used.clear()
        result["local_session"] = session(model,amended,bundle,size)
        result["local_stream"] = compare(x,*model.forward(x),amended.forward(x),amended)
        need(model.used==set(model.tensors),"incomplete")
        result["tensors"] = len(model.used)
        result["operators"] = op_error(model,amended)
        result["probes"] = probes(model,amended,base)
        result["folded_drive_change"] = err(amended.folded["drive"],base.folded["drive"])
        return result


if __name__=="__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("models","drives","bundle"):
        p.add_argument(name,type=Path)
    p.add_argument("sizes",choices=tuple(PINS),nargs="+")
    p.add_argument("--output",type=Path)
    a = p.parse_args()
    for s in a.sizes:
        result = physical(a.models,a.drives,a.bundle,s)
        if a.output:
            a.output.mkdir(exist_ok=True,parents=True)
            with (a.output/(s+".json")).open("x") as file:
                file.write(json.dumps(result,indent=1,allow_nan=False)+"\n")
        else:
            recorded = json.loads((DEST/"physical"/(s+".json")).read_bytes())
            need(recorded==result,"physical readout differs")
        print(s,result["operators"],result["probes"]["mismatched_levels"],flush=True)
