"""Freeze joint feedback policies using only the four GRID development speakers."""

import argparse
import os
from pathlib import Path
import time

import numpy as np

import feedback
import gauge
import holdout as h
import hull
import menu
import panel
import projection
import receiver
import render_selected
import score
import score_rows
import study as s


PROTO="e3d57547079e9eebf3b95c0435a513c01ba3c4102d38e53d1be22ae75480ed96"
SIGNED="03f8c284b837e60c99af297006ca5a35d8423434d2b06c0310acb22487ed7a8b"
FINAL=s.OUT/"verified.json"
OUT=panel.OUT
LOCK=OUT/"pricing.json"
PARENTS=tuple(s.PARENTS)
MODEL={name:name+"_S" for name in PARENTS}
BOOT=814721


def approved():
    policy=s.approved(PROTO)
    result=h.read(FINAL)
    if s.sha(FINAL)!=SIGNED or result["profile"]!=PROTO:
        raise ValueError("iteration")
    models={}
    for seed in PARENTS:
        slot=MODEL[seed]
        mark=s.confirm(slot,"next",PROTO,policy)
        f=s.folder(slot)
        item=result["paths"][slot]
        selected=h.read(f/"selection.json")
        key=s.sha(s.model_path(slot,True))
        if (
            not selected["adopt"] or mark["head"]!=item["witness"]["head"]
            or key!=selected["model"] or key!=item["delivery"]["model"]
            or mark["disposition"]!="UsedByNextTask" or key!=h.read(f/"active.json")["model"]
        ):
            raise ValueError("active model")
        models[seed]=key
    return dict(profile=PROTO,verification=SIGNED,models=models,trial=s.sha(panel.PLAN),
                schedule=s.sha(panel.SCHEDULE),development=h.read(h.PANEL)["split"]["dev"]["sources"],
                source=s.sha(__file__),modules={m.__name__:s.sha(m.__file__) for m in (
                    panel,hull,projection,menu,feedback,render_selected,gauge,receiver,
                    score,score_rows,h
                )},boot=BOOT,scale=hull.SCALE,tickets=hull.TOTAL)


def prefix(audio,video):
    # Only the prefix can enter this map. Audio energy uses raw PCM units.
    n=len(audio)
    if audio.shape!=(n,4,1600) or video.shape!=(n,4,5,32,32,3):
        raise ValueError("prefix")
    g,norm,cut=h.reference(s.ASSETS)
    b=[]
    w=[]
    gaps=[]
    for idx,ids,cue in score_rows.blocks(n,32):
        view=receiver.Visible(tuple(receiver.PROMPTS[q] for q in cue),audio[ids],video[ids])
        logits=render_selected.root(view,g,norm)
        b.append(gauge.root(cut,cue,logits))
        w.append(logits.argmax(1))
        ordered=np.sort(logits,axis=1)
        gaps.append(ordered[:,-1]-ordered[:,-2])
    energy=np.square(audio.astype(np.float64)).mean((1,2))
    return dict(root=np.concatenate(b),draft=np.concatenate(w),gap=np.concatenate(gaps),
                energy=np.repeat(energy,2))


def bands(obs,splits):
    b=obs["root"]
    gap=np.asarray(splits["gap"])[b]
    energy=np.asarray(splits["energy"])[b]
    return (obs["gap"]>gap).astype(np.int64)+2*(obs["energy"]>energy).astype(np.int64)


def dev():
    raw,info,_=h.rg.roster(s.ASSETS/"check",s.ASSETS/"validated",h.rg.c.GROUPS["dev"])
    if info!=h.read(h.PANEL)["split"]["dev"]:
        raise ValueError("development")
    base,meta=score.load(s.OLD,"dev","base",h.locked(s.HOME,s.OLD))
    cur=prefix(raw["audio"][:,:4],raw["video"][:,:4])
    if any(not np.array_equal(base[k],cur[k]) for k in ("root","draft")):
        raise ValueError("prefix mismatch")
    limits={k:[float(np.median(cur[k][cur["root"]==b])) for b in range(4)] for k in ("gap","energy")}
    changes,z=feedback.possible(raw,base["draft"],h.reference(s.ASSETS))
    if not np.array_equal(z,base["signal"]):
        raise ValueError("signal")
    base.update(band=bands(cur,limits),disagree=changes)
    code=dict(base=meta["archive"],features=h.stamp(cur),band=h.stamp({"keys":base["band"]})["keys"],
              frequencies=np.bincount(4*base["root"]+base["band"],minlength=16).reshape(4,4).tolist(),
              thresholds=limits)
    return raw,base,code


def train_group(base,out,mode_list=hull.MODES,prior=True):
    _,_,u=menu.delivered(base["quality"][:,:,:4],out["quality"][:,:,:4])
    policies={k:[] for k in mode_list}
    for b in range(4):
        select=base["root"]==b
        folded=hull.fold(base["signal"][select],base["disagree"][select],
                         base["band"][select],u[select],prior)
        for mode in mode_list:
            policies[mode].append(hull.optimize(*folded,mode))
    return policies


def generate(seed):
    if LOCK.exists() or (OUT/"estimated").exists():
        raise FileExistsError("already locked")
    pins=approved()
    raw,base,code=dev()
    folder=OUT/"dev"
    key=pins["models"][seed]
    start=time.process_time()
    measured=score.grade(raw,s.ASSETS,s.model_path(MODEL[seed],True),key,"H")
    if not np.array_equal(raw["labels"].reshape(-1,1)==measured["words"],measured["quality"][:,:,0]):
        raise ArithmeticError("decoded words")
    archive=h.pack(folder/(seed+".npz"),measured)
    policies=train_group(base,measured)
    report=dict(seed=seed,model=key,pins=pins,development=code,policies=policies,
                files=int(measured["sizes"].size),bytes=int(measured["sizes"].sum()),
                cache=archive,cpu=time.process_time()-start)
    print(h.save(folder/(seed+".json"),report),seed,report["files"],report["cpu"],flush=True)


def lock():
    if (OUT/"estimated").exists():
        raise ValueError("already tested")
    pins=approved()
    rows={}
    common=None
    for seed in PARENTS:
        path=OUT/"dev"/(seed+".json")
        state=h.read(path)
        tab=h.bundle(path.with_suffix(".npz"),state["cache"])
        if common is None:
            common=state["development"]
        if (
            state["seed"]!=seed or state["pins"]!=pins or state["development"]!=common
            or state["model"]!=pins["models"][seed] or state["files"]!=tab["sizes"].size
            or state["bytes"]!=int(tab["sizes"].sum())
        ):
            raise ValueError("policy inputs")
        rows[seed]=dict(source=s.sha(path),**{k:state[k] for k in ("files","bytes","cpu","policies","cache")})
    print(h.save(LOCK,dict(pins=pins,dev=common,rows=rows)),flush=True)


def read(version):
    result=h.read(LOCK)
    if s.sha(LOCK)!=version or result["pins"]!=approved():
        raise ValueError("frozen computation drift")
    return result


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("step",choices=("dev","lock"))
    p.add_argument("seed",choices=PARENTS,nargs="?")
    os.umask(0o077)
    a=p.parse_args()
    generate(a.seed) if a.step=="dev" else lock()
