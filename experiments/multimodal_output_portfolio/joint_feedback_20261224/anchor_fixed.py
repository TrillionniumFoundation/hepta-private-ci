"""Counterfactual text retention at every generation, observing only the realized refresh."""
from pathlib import Path
import sys
import time

import numpy as np
import torch

from hard_paths import pricing
from join_base import Context
from join_hard import readout
from join_eval import ce
from tower import ROOT, TRAIN, TEST, check, output, identity, peak, file_hash, fingerprint
from tower_directions import read, ARMS, pair


VARIANTS = ("edited","head","cached","closed")
CASES = ("base",)+tuple(f"{k}_{t}" for t in VARIANTS for k in ARMS[1:])
TOL = 1.e-12


def start(bundle,x):
    return bundle[0].begin(x,torch.ones(4),bundle[1])


def next_state(bundle,root,k,f):
    return bundle[0].observe(root,k,torch.tensor(f,dtype=torch.float64),bundle[1],bundle[2],
                             kind="differentiable_feedback").state


def integer(bundle,state):
    from neural_media_tree import integer_policy
    return np.asarray(integer_policy(bundle[0].policy(state))[0])/16


class Replay:
    def __init__(self,store,source,model,dst,phase):
        self.ctx = Context(store,source/"bank_01",model,dst)
        self.meta = read(store/"join-freeze.json")["fit"]["fixed_update"]
        self.ids = TRAIN if phase=="training" else TEST
        self.ref = read(store/f"tower-budget-{phase}.json")
        check(all(file_hash(ROOT/k)==v for k,v in self.ref["sources"].items()) and
              self.ref["phase"]==phase, "frozen directions")
        path = store/f"budget-{phase}-cache.pt"
        check(file_hash(path)==self.ref["cache"], "cache")
        data = torch.load(path,weights_only=True,map_location="cpu")
        check(data["phase"]==phase and tuple(data["views"])==ARMS, "scope")
        self.views = data["views"]
        self.bundles = {}
        for k,a in self.views.items():
            _,b = self.ctx.restore(store/"join-weights1"/"fixed_update.pt",self.meta)
            check(fingerprint({"x":a["x"]})==a["features"]==self.ref["features"][k] and
                  a["x"].shape==(8,4,768) and a["weights"]==self.ref["steps"][k]["weights"], "input")
            h = dict(b[0].named_optimizer_tensors(*b[1:]))
            check(h.keys()==a["hepta"].keys(), "head names")
            for n,p in h.items():
                value = a["hepta"][n]
                check(p.shape==value.shape and p.dtype==value.dtype, "layout")
                p.copy_(value)
            self.bundles[k] = b
        self.verify()

    def verify(self):
        for k,b in self.bundles.items():
            check(identity(b)==self.ref["steps"][k]["hepta"], "bound readout")
            check(fingerprint({"x":self.views[k]["x"]})==self.ref["features"][k],"immutable")
        self.ctx.check()

    def case(self,j,k):
        return self.bundles[k],self.views[k]["x"][j]


def execute(base, new, variant, targets):
    """Each state's proposals are selected before access to their target scores."""
    old, a = base
    b, x = new
    root = start(b,x)
    other = start(old,a) if variant in ("closed","cached") else None
    saved = {}
    if variant=="cached":
        saved = {u:old[0].head(other,0,u) for u in (-1,0,1)}
    tags, valid = [], []
    def proposal(state,shadow,k,u,need):
        if k or variant=="edited":
            h = b[0].head(state,k,u)
        elif variant=="head":
            # The live state belongs to the edited wrapper. Pass the 16-number
            # F32 readout to the old base head. No foreign state object.
            b[0]._state(state,live=True)
            signal = b[0].readout32(state)
            h = old[0].base.head(signal,0,u)
            check(h.shape==(64,257) and h.dtype==torch.float32 and torch.isfinite(h).all(), "old readout")
        elif variant=="cached":
            h = saved[u]
        else:
            check(variant=="closed" and shadow is not None, "mode")
            h = old[0].head(shadow,0,u)
        q,f,ok,_ = readout(k,h,targets[k],need)
        if not k:
            ids = h.argmax(-1).tolist()
            n = ids.index(256) if 256 in ids else 64
            tags.append(bytes(ids[:n]))
            valid.append(bool(ok))
        return q,f
    q = np.empty((73,4))
    law = np.empty((9,5))
    law[0] = integer(b,root)
    for k in range(4):
        q[0,k] = proposal(root,other,k,0,False)[0]
    for j in range(8):
        i,k = j+1,j//2
        q[i] = q[0]
        q[i,k],f = proposal(root,other,k,2*(j%2)-1,True)
        # Both systems see the same selected observation. The target score never enters a state.
        s = next_state(b,root,k,f)
        old_s = next_state(old,other,k,f) if variant=="closed" else None
        law[i] = integer(b,s)
        for u in range(8):
            t = i*8+u+1
            q[t] = q[i]
            q[t,u//2] = proposal(s,old_s,u//2,2*(u%2)-1,False)[0]
    check(len(tags)==len(valid)==19, "text calls")
    return q,law,tags,valid


def summarize(group):
    d = {k:dict(ce=ce([r[k] for r in group]),mean=float(np.mean([r[k] for r in group])))
         for k in ("hard_fixed","hard_budget","hard_direct")}
    for k in ("quality","initial","fee","stop","gross","worst_text"):
        d[k] = np.mean([r[k] for r in group], axis=0).tolist()
    return d


def compare(raw,summary):
    out = {}
    for name,rows in raw.items():
        changes = {k:pair([v[k] for v in rows], [v[k] for v in raw["base"]])
                   for k in ("hard_fixed","hard_budget","hard_direct")}
        tests = {}
        for key,items,q in (("direct",["hard_direct"],"initial"),("tree",["hard_fixed","hard_budget"],"quality")):
            dq = np.array(summary[name][q])-np.array(summary["base"][q])
            benefit = min(changes[k]["change"] for k in items)
            worst = min(changes[k]["worst"] for k in items)
            tests[key] = dict(quality_change=dq.tolist(), minimum_gain=benefit, worst=worst,
                              extra_fee_limit=max(0.,benefit),
                              admissible=bool(dq.min()>=-TOL and worst>=-TOL and benefit>TOL))
        out[name] = dict(contrast=changes, **tests)
    return out


def choose(pairs):
    choices = {}
    for key in ("direct","tree"):
        opt = {}
        for rule in ("plain","protected"):
            best = "base"
            for k in CASES[1:]:
                t = pairs[k][key]
                if rule=="protected" and not t["admissible"]:
                    continue
                if t["minimum_gain"]>pairs[best][key]["minimum_gain"]+TOL:
                    best = k
            opt[rule]=best
        choices[key]=opt
    return choices


@torch.no_grad()
def run(store,source,model,dst,phase):
    begin = time.monotonic()
    check(phase in ("training","evaluation"), "phase")
    names = ["ANCHOR.md","anchor.py","anchor_fixed.py","tower_directions.py","hard_paths.py","join_hard.py",
             "risk_value.py","join_eval.py","tower.py","tower-budget-"+phase+".json"]
    out = store/("anchor-"+phase+".json")
    check(not out.exists(), "fresh")
    training = phase=="training"
    if not training:
        names.append("anchor-training.json")
        frozen=read(store/names[-1])
        check(frozen["phase"]=="training" and frozen["decisions"]==choose(frozen["pairs"])
              and all(file_hash(ROOT/k)==v for k,v in frozen["sources"].items()), "freeze")
    obj = Replay(store,source,model,dst,phase)
    # Equal weights on two independent owners must reproduce all 73 outcomes.
    left=obj.case(0,"base")
    _,twin=obj.ctx.restore(store/"join-weights1"/"fixed_update.pt",obj.meta)
    check(twin[0] is not left[0][0] and identity(twin)==identity(left[0]), "two wrappers")
    before=execute(left,left,"edited",obj.ctx.targets(obj.ids[0]))
    for version in ("head","closed"):
        test=execute(left,(twin,left[1]),version,obj.ctx.targets(obj.ids[0]))
        check(all(np.array_equal(before[j],test[j]) for j in (0,1)) and
              test[2:]==before[2:], "cross-owner replay")
    active, fixed = {k:[] for k in CASES}, {k:[] for k in CASES}
    count = {k:dict(invalid=0,changed=0,law=0,against_edit=0,first_changed=0,seconds=0.) for k in CASES}
    for j,i in enumerate(obj.ids):
        target = obj.ctx.targets(i)
        base = obj.case(j,"base")
        edited = {}
        # Keep the original and edited laws for subsequent counterfactuals.
        for name in CASES:
            k,t = name.split("_") if name!="base" else ("base","edited")
            start_time = time.monotonic()
            q,law,tags,flags = execute(base,obj.case(j,k),t,target)
            clock = time.monotonic()-start_time
            if name=="base":
                original,code = law,tags
            if t=="edited":
                edited[k] = law
            c = count[name]
            c["seconds"]+=clock
            c["invalid"]+=sum(not v for v in flags)
            c["changed"]+=sum(a!=b for a,b in zip(tags,code,strict=True))
            c["first_changed"]+=int(tags[0]!=code[0])
            c["law"]+=int((law!=original).any(1).sum())
            c["against_edit"]+=int((law!=edited[k]).any(1).sum())
            if t in ("closed","cached"):
                check(tags[:3]==code[:3], "root protection")
            for arr,a in [(active,law),(fixed,original)]:
                z=pricing(a,q)
                z["initial"]=q[0].tolist()
                arr[name].append(z)
        print("repriced",phase,j+1,round(time.monotonic()-begin,2),peak(),flush=True)
    obj.verify()
    s={k:summarize(v) for k,v in active.items()}
    f={k:summarize(v) for k,v in fixed.items()}
    for k in ARMS:
        z = s["base" if k=="base" else k+"_edited"]
        ref=obj.ref["scores"][k]
        for metric in ("hard_fixed","hard_budget","hard_direct"):
            check(abs(z[metric]["ce"]-ref[metric]["ce"])<TOL,"hard price parity")
        check(np.max(abs(np.array(z["quality"])-np.array(ref["quality"])))<TOL, "heads")
    pairs=compare(active,s)
    choices=choose(pairs) if training else frozen["decisions"]
    output(out,dict(cross_owner_checked=True,sources={k:file_hash(ROOT/k) for k in names},phase=phase,n=len(obj.ids),
                    summaries=s,fixed_law=f,changes=count,pairs=pairs,decisions=choices,
                    seconds=time.monotonic()-begin,peak_kib=peak()))


if __name__=="__main__":
    run(*(Path(p) for p in sys.argv[1:5]),sys.argv[5])
