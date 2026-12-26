"""Recompute the locked calibration scores directly from terminal files and speaker totals."""

import argparse
import os

import numpy as np

import alt_joint
import holdout as h
import independent
import last_capture as last
import last_fit as fit
import last_grade as grade
import study as s


def run(version):
    record=h.read(grade.REPORT)
    if s.sha(grade.REPORT)!=version or record["source"]!=s.sha(grade.__file__):
        raise ValueError("outcome identity")
    fixture=record["plans"],record["admission"]
    shared,_=fit.sealed(fixture[0])
    history=h.read(fit.LOCK)
    base,receipt=grade.load("reference",*fixture)
    count=len(base["actor"])
    if receipt!=record["references"]["reference"] or count!=record["requests"]:
        raise ValueError("reference")
    group=np.array([last.PEOPLE.index(a) for a in base["actor"]])
    cells=base["root"]*4+base["signal"]
    n=np.bincount(group*16+cells,minlength=192).reshape(12,16)
    ids=np.random.default_rng(815321).integers(12,size=(32768,12))
    multi=np.vstack([np.ones(12,dtype=int),np.column_stack([(ids==j).sum(1) for j in range(12)]),
                     1-np.eye(12,dtype=int)])
    methods=("S","D","flat_S","flat_D")
    values={m:[] for m in methods+("in_S","in_D","out_S","out_D")}
    stats={m:[] for m in methods}
    discrepancy=[]
    def match(a,b):
        discrepancy.append(float(np.max(np.abs(np.array(a)-np.array(b)))))
    for seed in fit.SEEDS:
        arm,receipt=grade.load(seed,*fixture)
        if receipt!=record["references"][seed]:
            raise ValueError("arm")
        row=history["rows"][seed]
        plans=shared[seed]|row["shared"]["linear"]
        for m in methods:
            u=alt_joint.direct(base,arm,plans[m])
            mass=np.bincount(16*group+cells,weights=u[:,0],minlength=192).reshape(12,16)
            j=independent.recompute(mass,n,multi)
            avg=u.mean(0)
            avg[0]=j[0]
            old=record["values"][seed][m]
            match(avg,[old["J"],*old["quality"],old["net"],old["paid"],old["buys"],*old["edits"]])
            values[m].append(j)
            stats[m].append(avg)
        for m in ("S","D"):
            # The inner loop assigns test speakers to omitted calibration people.
            # Aggregate their individual literal branches before recomputing J.
            by_policy=np.zeros((12,12,16))
            for j in range(12):
                policy=row["delete"][str(j)]["policies"][m]
                y=alt_joint.direct(base,arm,policy)[:,0]
                np.add.at(by_policy[j],(group,cells),y)
            rotations=[]
            for k in range(12):
                mass=np.full((12,16),np.nan)
                for j in range(12):
                    person=(j-k)%12
                    mass[person]=by_policy[j,person]
                rotations.append(independent.recompute(mass,n,multi))
            match([v[0] for v in rotations],record["rotations"][seed][m])
            values["out_"+m].append(rotations[0])
            values["in_"+m].append(sum(rotations[1:])/11)
    for m in methods:
        match(np.mean(stats[m],axis=0),record["means"][m])
    for m in ("in_S","out_S","in_D","out_D"):
        match(np.mean(values[m],axis=0)[0],record["rotation_mean"][m])
    diagnostics={"D-flat_D","S-flat_S","in_D-out_D","in_S-out_S","in_D-in_S","out_D-out_S"}
    if set(record["contrasts"])!={"D-S"} or set(record["diagnostics"])!=diagnostics:
        raise ValueError("contrast list")
    errors=[]
    for name,entry in (record["contrasts"]|record["diagnostics"]).items():
        x,y=name.split("-")
        delta=np.array(values[x])-np.array(values[y])
        v=delta.mean(0)
        draw=v[1:-12]
        if name=="D-S":
            q=independent.percentile(draw,.05)
            if (q>0)!=entry["passed"]:
                raise ArithmeticError("primary verdict")
            errors.extend([abs(q-entry["lower"]),abs(independent.percentile(draw,1/60)-entry["stricter"])])
        errors.extend([abs(float(v[0])-entry["delta"]),
                       abs(independent.percentile(draw,.025)-entry["interval"][0]),
                       abs(independent.percentile(draw,.975)-entry["interval"][1]),
                       abs(float(v[-12:].min())-entry["deleted"][0]),
                       abs(float(v[-12:].max())-entry["deleted"][1]),
                       float(np.max(np.abs(delta[:,0]-entry["seeds"])))])
    if (max(errors)>2e-13 or max(discrepancy)>2e-12
        or not np.isfinite(errors+discrepancy).all()):
        raise ArithmeticError((max(errors),max(discrepancy)))
    result=dict(report=version,source=s.sha(__file__),branch=s.sha(alt_joint.__file__),
                risk=s.sha(independent.__file__),count=len(multi)*84,branches=count*84,
                endpoints=max(errors),measurement=max(discrepancy))
    print(h.save(last.OUT/"cross.json",result),flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("version")
    os.umask(0o077)
    run(p.parse_args().version)
