"""Reduce a locked result to sufficient statistics for independent speaker reweighting."""

import argparse
import os
from pathlib import Path

import numpy as np

import alt_joint
import confirm_repeat as repeat
import fit_policy as fp
import grade_joint as grade
import holdout as h
import last_capture as last
import last_fit as fit
import last_grade
import study as s


OUT=Path("resample1")


def make(number,pin):
    module={5:grade,6:repeat,7:last_grade}[number]
    if s.sha(module.REPORT)!=pin:
        raise ValueError("result pin")
    data=h.read(module.REPORT)
    if data["source"]!=s.sha(module.__file__):
        raise ValueError("evaluation source")
    if number==5:
        args=tuple(data[k] for k in ("pricing","support","admission"))
        policies={k:v["policies"] for k,v in grade.confirm(*args[:2])["rows"].items()}
    else:
        args=data["plans"],data["admission"]
        if number==6:
            policies,_=repeat.verify(args[0])
        else:
            policies,_=fit.sealed(args[0])
            lock=h.read(fit.LOCK)
    base,ref=module.load("reference",*args)
    if ref!=data["references"]["reference"]:
        raise ValueError("reference")
    people=np.array([last.PEOPLE.index(a) for a in base["actor"]])
    where=16*people+base["root"]*4+base["signal"]
    counts=np.bincount(where,minlength=192).reshape(12,16)
    rows=[]
    lookup={}
    def index(row):
        key=row.tobytes()
        if key not in lookup:
            lookup[key]=len(rows)
            rows.append(row.tolist())
        return lookup[key]
    plans={}
    def encode(values):
        mass=np.bincount(where,weights=values,minlength=192).reshape(12,16)
        if not np.isfinite(mass).all() or (mass>counts*.25).any() or (mass<-.02*counts).any():
            raise ArithmeticError("utility limits")
        return [index(v) for v in mass]
    for seed in fp.PARENTS:
        test,record=module.load(seed,*args)
        if record!=data["references"][seed]:
            raise ValueError("weights")
        one=lambda rule:alt_joint.direct(base,test,rule)[:,0]
        cases={m:encode(one(p)) for m,p in policies[seed].items()}
        if number==7:
            z=lock["rows"][seed]
            cases.update({m:encode(one(p)) for m,p in z["shared"]["linear"].items()})
            for m in fit.KINDS:
                matrix=np.array([one(z["delete"][str(q)]["policies"][m]) for q in range(12)])
                for r in range(12):
                    cases[m+str(r)]=encode(matrix[(people+r)%12,np.arange(len(people))])
        plans[seed]=cases
    report=dict(version=1,number=number,source=s.sha(__file__),branch=s.sha(alt_joint.__file__),
                results=pin,bootstrap=data["boot"],counts=counts.tolist(),rows=rows,plans=plans)
    print(h.save(OUT/f"panel{number}.json",report),len(rows),flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("number",type=int,choices=(5,6,7))
    p.add_argument("pin")
    os.umask(0o077)
    make(**vars(p.parse_args()))
