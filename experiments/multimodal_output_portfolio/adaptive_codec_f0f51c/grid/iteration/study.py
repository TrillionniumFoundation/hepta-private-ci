"""Bindings and sub-process interface for a research-only GRID iteration."""

import argparse
import os
from pathlib import Path
import json
import subprocess
import time

import numpy as np
import scipy

import cohorts
import credit_lock
import development
import exposures
import fit_words
import holdout as h
import interval_words
import marginal
import native_word
import receiver
import serve_credit


# Run in a private study directory. The examples use these relative locations.
HOME=Path("replica1/complete")
OLD=Path("evaluation1")
ASSETS=Path("../grid-evaluation")
NATIVE=Path("output")
BANK=Path("credit1")
DATA=Path("identity")
OUT=Path("iteration1")
HOST=Path("owner-sandbox/runner")
WITNESS=(HOST/"target/debug/grid-witness").resolve()
HERE=cohorts.HERE
PARENTS=exposures.SLOTS
SLOTS=tuple(p+"_"+k for p in PARENTS for k in ("S","W"))
RUST=HERE/"rust_v1.json"
COMPILED=HERE/"executable_v1.json"
SCHEDULE=HERE/"schedule_v1.json"
PLAN=HERE/"PLAN_ZH.md"
PROFILE=OUT/"profile.json"
ADMISSION=OUT/"admission.json"
BOOT=803411
DRAW=803409
FAIL={"A":803401,"C":803407}
LEVEL=.05/9
LOCAL=("study.py","cohorts.py","task_stream.py","learn.py","evaluate.py","adjudicate.py")
HISTORY="c31de1433819c87a2d1f515aa82f0f65c94a5cfcc8892e05ab1cc83e5a3c2251"


def sha(p):
    return h.rg.sha(Path(p))


def digest(x):
    return h.digest(h.text(x))


def role(slot):
    if slot not in SLOTS:
        raise ValueError("role")
    return slot.split("_")


def folder(slot):
    role(slot)
    return OUT/"slots"/slot


def parent_path(seed):
    if seed not in PARENTS:
        raise ValueError("parent")
    return h.weights(HOME,ASSETS,seed)


def model_path(slot,selected):
    seed,_=role(slot)
    if type(selected) is not bool:
        raise ValueError("selection")
    return folder(slot)/"candidate.npz" if selected else parent_path(seed)


def policy(trust):
    if sha(OUT/"authority/verifiers.json")!=trust:
        raise ValueError("research identities")
    book=credit_lock.selected(HOME,OLD,BANK,HISTORY)
    models=h.read(HOME/"models.json")["models"]
    for name in PARENTS:
        if sha(parent_path(name))!=models[name] or models[name]!=book["models"][name]["B"]["model"]:
            raise ValueError("different parent")
    manifest=h.read(RUST)
    if not all(sha(Path("owner-sandbox")/k)==v["sha256"] for k,v in manifest["files"].items()):
        raise ValueError("unverified Rust source")
    if not all(sha(HOST/k)==v for k,v in h.read(COMPILED).items()):
        raise ValueError("research binary")
    src=(credit_lock,development,exposures,fit_words,interval_words,
         marginal,native_word,serve_credit)
    return dict(
        format=1,parents={k:models[k] for k in PARENTS},history=HISTORY,
        replicas=h.locked(HOME,OLD),trust=trust,plan=sha(PLAN),schedule=sha(SCHEDULE),
        rust=sha(RUST),compiled=sha(COMPILED),decoder=cohorts.design(),word=sha(native_word.LOCK),
        sources={k:sha(HERE/k) for k in LOCAL},upstream={m.__name__:sha(m.__file__) for m in src},
        bootstrap=BOOT,draw=DRAW,outages=FAIL,level=LEVEL,iterations=32768,penalty=.01,
        numpy=np.__version__,scipy=scipy.__version__,
    )


def approved(token):
    obj=h.read(PROFILE)
    if sha(PROFILE)!=token or obj!=policy(obj["trust"]):
        raise ValueError("frozen evaluation/implementation drift")
    return obj


def rule(slot,binding):
    _,kind=role(slot)
    return digest(dict(method=kind,penalty=binding["penalty"],cpu=binding["sources"]["learn.py"],
                       math=binding["upstream"]["marginal"],history=binding["history"]))


def components(model,model_key):
    def fields(prefix):
        return sorted(k for k in model if k.startswith(prefix))
    def group(keys):
        if not keys:
            raise ValueError("empty component")
        return digest({k:dict(shape=list(model[k].shape),kind="fp64le",
                               bytes=h.digest(model[k].astype("<f8").tobytes())) for k in keys})
    heads=fields("text.")
    encoder=fields(("voice.","vision.","merge."))
    rest=sorted(set(model)-set(encoder)-set(heads))
    if set(heads)!=set(fit_words.KEYS) or len(model)!=len(encoder)+len(heads)+len(rest):
        raise ValueError("partition")
    return dict(
        base=group(rest),encoder=group(encoder),heads=group(heads),composition=model_key,
        normalizer=h.read(h.REF)["normalizer"],calibration=sha(h.CUT),
        tokenizer=digest(dict(prompts=receiver.PROMPTS,packet=sha(h.GRID/"peer/packet.py"))),
        numeric_profile=digest(dict(dtype="fp64",numpy=np.__version__,hia=sha(native_word.LOCK))),
        output_schema=sha(h.GRID/"peer/packet.py"),state_schema=sha(h.GRID/"peer/motion.py"),
        state_semantics=digest(dict(receiver=sha(receiver.__file__),scope="new request, no carry")),
    )


def call(slot,operation,token,trust):
    role(slot)
    if sha(WITNESS)!=h.read(COMPILED)["target/debug/grid-witness"]:
        raise ValueError("witness file")
    p=subprocess.run([str(WITNESS),operation,slot,trust,token],cwd=OUT,timeout=20,
                     capture_output=True,text=True)
    if p.returncode:
        raise RuntimeError((slot,operation,p.stderr[:400]))
    ver=json.loads(p.stdout)
    if ver["slot"]!=slot:
        raise ValueError("crossed chain")
    return ver


def emit(slot,stage,body,token,binding):
    # Frozen evidence precedes a seal. A restart with identical evidence can
    # finish that seal and recover an unflushed checkpoint.
    path=folder(slot)
    order=["request","experience","dataset","training","evaluation","proposal","selection","next"]
    j=order.index(stage)
    old=path/(stage+".json")
    earlier=path/"marks"
    check=earlier/(stage+".json")
    data=dict(slot=slot,stage=stage,**body)
    if j:
        parent="evaluation" if stage=="selection" and not body["adopt"] else order[j-1]
        prev=h.read(earlier/(parent+".json"))
        if prev["awaiting"]!=stage:
            raise ValueError("predecessor")
        data["previous"]=prev["head"]
    if old.exists():
        data["observed"]=h.read(old)["observed"]
    else:
        data["observed"]=int(time.time())
    saved=h.save(old,data)
    if check.exists():
        prior=h.read(check)
        if not (path/(stage+".seal")).is_file() or prior["stages"][-1]!=stage:
            raise ValueError("inconsistent mark")
        return saved,prior
    mark=call(slot,stage,token,binding["trust"])
    if mark["stages"][-1]!=stage:
        raise ValueError("unexpected stage")
    h.save(check,mark)
    return saved,mark


def confirm(slot,stage,token,binding,audit=False):
    cur=call(slot,"audit" if audit else "inspect",token,binding["trust"])
    witness=h.read(folder(slot)/"marks"/(stage+".json"))
    if (
        cur["stages"][-1]!=stage
        or any(v!=witness[k] for k,v in cur.items() if k not in ("negative","replays"))
        or audit and (cur["negative"]!=6*(len(cur["stages"])-1) or cur["replays"]!=len(cur["stages"])-1)
    ):
        raise ValueError("stage or durable head")
    return cur


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("trust")
    os.umask(0o077)
    rec=policy(p.parse_args().trust)
    print(h.save(PROFILE,rec),flush=True)
