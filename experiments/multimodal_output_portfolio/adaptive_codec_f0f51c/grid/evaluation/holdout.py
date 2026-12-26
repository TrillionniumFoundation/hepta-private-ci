"""Shared identities. The pricing interface sees counts, never scored final rows."""

import hashlib
import json
import os
from pathlib import Path

import numpy as np
import gauge
import receiver
import render_selected
import roster_grid as rg

GRID=Path(__file__).resolve().parents[1]
HERE=GRID/"evaluation"
CUT=GRID/"training/gauge_v1.json"
REF=GRID/"peer/test_sources.json"
PANEL=GRID/"sources_v1.json"
SEEDS=(17,71,131)
ARMS=("HP","HS","FP","RP","HO")
SLOTS=[str(s)+a for s in SEEDS for a in ARMS]
PLAN_SEED=508711
FAIL_SEED=508713


def read(p):
    return json.loads(p.read_text())


def text(data):
    return (json.dumps(data,allow_nan=False,separators=(",",":"),sort_keys=True)+"\n").encode()


def digest(data):
    return hashlib.sha256(data).hexdigest()


def stamp(data):
    return {k:digest(np.ascontiguousarray(a).tobytes()) for k,a in data.items()}


def save(p,data):
    p.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
    obj=text(data)
    if not p.exists():
        temp=p.with_name(f"{p.name}.{os.getpid()}.new")
        with temp.open("xb") as f:
            f.write(obj)
            f.flush()
            os.fsync(f.fileno())
        os.link(temp,p)
        temp.unlink()
    if p.read_bytes()!=obj:
        raise ValueError(("record changed",p.name))
    return digest(obj)


def pack(p,tab):
    p.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
    if not p.exists():
        tmp=p.with_name(f"{p.name}.{os.getpid()}.new")
        with tmp.open("xb") as f:
            np.savez(f,**tab)
            f.flush()
            os.fsync(f.fileno())
        os.link(tmp,p)
        tmp.unlink()
    with np.load(p,allow_pickle=False) as data:
        if (
            set(tab)!=set(data.files)
            or any(tab[k].dtype!=data[k].dtype or not np.array_equal(tab[k],data[k]) for k in tab)
        ):
            raise ValueError("array readback")
    return rg.sha(p)


def bundle(p,token):
    if rg.sha(p)!=token:
        raise ValueError("array identity")
    with np.load(p,allow_pickle=False) as z:
        return dict(z)


def pin():
    names=[
        "sources_v1.json","TRIAL_ZH.md","training/gauge_v1.json","peer/test_sources.json",
        "peer/receiver.py","peer/motion.py","peer/grading.py","peer/packet.py",
        "peer/score_rows.py","heads/render_selected.py","heads/menu.py","heads/PLAN_ZH.md",
        "heads/pricing.py","market/outcome_table.py","market/certificate.py",
        "market/pooled.py","market/exact_budget.py","market/contracts.py","market/gauge.py",
        "market/omission.py","market/paired_loss.py",
        "evaluation/holdout.py","evaluation/score.py","evaluation/lock.py",
        "evaluation/PROTOCOL_ZH.md",
    ]
    return {
        "source":{n:rg.sha(GRID/n) for n in names},
        "media":rg.signature(),"numpy":np.__version__,
    }


def reference(assets):
    ref=read(REF)
    cut=read(CUT)["cut"]
    if cut["model"]!=ref["gauge"]:
        raise ValueError("reference")
    return (
        receiver.load(assets/"gauge-v1.npz",ref["gauge"]),
        receiver.load(assets/"norm-v1.npz",ref["normalizer"]),
        cut,
    )


def weights(home,assets,slot):
    if slot not in SLOTS:
        raise ValueError("arm")
    if slot.endswith("HO"):
        return assets/(slot[:-1]+"P-market1.npz")
    return home/"updates"/slot/"model.npz"


def seal(home,assets,workspace):
    models=read(home/"models.json")
    if (
        set(models["models"])!=set(SLOTS)
        or models["ledger"]!=rg.sha(home/"checked.json")
        or models["reference"]!=read(REF) or models["cut"]!=rg.sha(CUT)
    ):
        raise ValueError("unverified release")
    for name,stamp_ in models["models"].items():
        if rg.sha(weights(home,assets,name))!=stamp_:
            raise ValueError(("model",name))
    reference(assets)
    release=dict(weights=rg.sha(home/"models.json"),versions=pin(),
                 failure=FAIL_SEED,assignment=PLAN_SEED)
    return save(workspace/"protocol.json",release)


def locked(home,workspace):
    file=workspace/"protocol.json"
    protocol=read(file)
    if (
        protocol["weights"]!=rg.sha(home/"models.json") or protocol["versions"]!=pin()
        or protocol["failure"]!=FAIL_SEED or protocol["assignment"]!=PLAN_SEED
    ):
        raise ValueError("protocol changed")
    return rg.sha(file)


def prefix(a,v,assets):
    if a.shape!=(len(a),4,1600) or v.shape!=(len(a),4,5,32,32,3):
        raise ValueError("strict prefix")
    g,norm,cut=reference(assets)
    roots=[]
    words=[]
    for lo in range(0,2*len(a),32):
        idx=np.arange(lo,min(lo+32,len(a)*2))
        visible=receiver.Visible(tuple(receiver.PROMPTS[q%2] for q in idx),a[idx//2],v[idx//2])
        logits=render_selected.root(visible,g,norm)
        roots.append(gauge.root(cut,idx%2,logits))
        words.append(logits.argmax(1))
    return np.concatenate(roots),np.concatenate(words)


def group(raw,assets):
    b,word=prefix(raw["audio"][:,:4],raw["video"][:,:4],assets)
    cut=read(CUT)["cut"]
    v=receiver.Visible(
        (receiver.PROMPTS[0],)*len(raw["audio"]),
        raw["audio"][:,:4],raw["video"][:,:4],
        raw["audio"][:,4:7],raw["video"][:,4:7],
    )
    signals=gauge.paid(cut,1,v.observe(1))+2*gauge.paid(cut,2,v.observe(2))
    return dict(root=b,draft=word,signal=np.repeat(signals,2),actor=np.repeat(raw["actor"],2))


def validate_plan(workspace):
    lock=read(workspace/"policies.json")
    if (
        lock["protocol"]!=rg.sha(workspace/"protocol.json") or
        lock["tables"]!=rg.sha(workspace/"tables.json") or
        lock["counts"]!=read(workspace/"counts.json")["counts"] or
        lock["prefix"]!=rg.sha(workspace/"counts.json")
    ):
        raise ValueError("unlocked plan")
    return lock
