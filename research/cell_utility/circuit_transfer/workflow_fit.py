"""Train on the earlier ordinary corpus, excluding both target teachers in all domains."""
from hashlib import sha256
from pathlib import Path
import sys

import numpy as np

import bridge as br
from grow_trial import dump
from probe_build import studies
from teachers import HERE, NAMES, prefix, require, summarize, weights
from tele_data import TOPICS

PILOTS = ("claude","mini")
TARGETS = ("gpt","o4")
AMOUNTS = ("128","all")
GATES = ("frozen","local","raw","soft","pooled")
METHODS = ("reply","flat","tool",*GATES)


def old(material):
    require(set(PILOTS).isdisjoint(TARGETS) and set(PILOTS+TARGETS)==set(NAMES),"roster")
    sets = [br.panel(material[key],pilot,0) for key in ("airline","retail") for pilot in PILOTS]
    z = np.vstack([p.x for p in sets]).astype(float)
    t = np.concatenate([p.y for p in sets]).astype(float)
    ids = [s for p in sets for s in p.sample]
    require(len(ids)==len(set(ids))==len(t),"old data")
    return z,t,ids


def head(rows,actions):
    """All reported hits use a gate and a conditional tool classifier from the same row budget."""
    raw = np.array([(*r.x,1) for r in rows if r.y>0],np.int64)
    y = np.array([r.y-1 for r in rows if r.y>0],np.int64)
    require(len(y)>0 and raw.shape==(len(y),65) and (y<actions-1).all(),"tools")
    h = raw.T@np.eye(actions-1,dtype=np.int64)[y]
    return br.quantize(br.factor(raw.T@raw+4*np.eye(65),h)),len(y)


def fit(study,pilot,z,t,ids):
    require(pilot in PILOTS and study.actions==14 and study.domain=="telecom","training")
    rows = study.collect(pilot,0,True)
    p = br.panel(study,pilot,0)
    require(len(rows)>512 and not set(p.sample).intersection(ids) and
            all(r.teacher==pilot and r.sample==sid and r.success and 0<=r.y<study.actions
                for r,sid in zip(rows,p.sample,strict=True)),"new data")
    trained,report = br.fit(z,t,p.x.astype(float),p.y.astype(float),p.raw.astype(float),
                            sha256(dump([*ids,*p.sample])).hexdigest())
    students,counts = {},{}
    for label in AMOUNTS:
        keep = rows[:128] if label=="128" else rows
        gates = trained[128 if label=="128" else "all"]
        flat = weights(summarize(keep,study.actions))
        tool,n = head(keep,study.actions)
        students[label] = dict(flat=flat,tool=tool,**{k:gates[k] for k in GATES})
        counts[label] = dict(n=len(keep),tools=n,student={
            k:sha256(w.astype("<i8").tobytes()).hexdigest() for k,w in students[label].items()})
    return students,dict(runs=counts,history=report)


def train(tau,tele):
    material = studies(tau,tele)
    base = old(material)
    students,profiles = {},{}
    for topic in TOPICS:
        for name in PILOTS:
            tag = topic+"_"+name
            students[topic,name],profiles[tag] = fit(material[topic],name,*base)
    files = ("workflow_sources.json","WORKFLOW_PLAN.md","workflow_fit.py","bridge.py","episode_solve.py",
             "probe_build.py","grow_trial.py","teachers.py","tele_data.py","sources.json","tele_sources.json",
             "../prefix.py","../overlap.py","../inputs.json","../moments.py")
    record = dict(profiles=profiles,pilots=PILOTS,targets=TARGETS,
                  files={k:sha256((HERE/k).read_bytes()).hexdigest() for k in files})
    return students,dump(record),material


def act(x,raw,student):
    require(raw.ndim==2 and raw.shape==(len(x),65) and x.shape[1]==24,"features")
    one = (raw@student["flat"]).argmax(1)
    tool = 1+(raw@student["tool"]).argmax(1)
    decisions = dict(reply=np.zeros(len(x),np.int64),flat=one,tool=tool)
    for k in GATES:
        gate = (raw if k=="raw" else x)@student[k]>0
        decisions[k] = np.where(gate,tool,0)
    require(tuple(decisions)==METHODS and all(((0<=v)&(v<14)).all() for v in decisions.values()),"indices")
    return decisions


if __name__=="__main__":
    tau,tele,lock = map(Path,sys.argv[1:])
    _,raw,_ = train(tau,tele)
    with lock.open("xb") as f:
        f.write(raw)
