"""Independent literal-path check of the three confirmatory and seven ancillary contrasts."""

import argparse
import os

import numpy as np

import alt_joint
import confirm_repeat as cr
import fit_policy as fp
import guard
import holdout as h
import independent
import repeat_panel as rp
import study as s


def run(estimate):
    summary=h.read(cr.REPORT)
    if s.sha(cr.REPORT)!=estimate or summary["source"]!=s.sha(cr.__file__):
        raise ValueError("measurement")
    args=(summary["plans"],summary["admission"])
    policies,_=guard.sealed(args[0])
    base,reference=cr.load("reference",*args)
    if reference!=summary["references"]["reference"]:
        raise ValueError("reference")
    ids=np.random.default_rng(815081).integers(12,size=(32768,12))
    multi=np.vstack([np.ones(12,dtype=int),np.column_stack([(ids==j).sum(1) for j in range(12)]),
                     1-np.eye(12,dtype=int)])
    index=np.array([rp.PEOPLE.index(a) for a in base["actor"]])*16+base["root"]*4+base["signal"]
    n=np.bincount(index,minlength=192).reshape(12,16)
    if n.sum()!=len(index) or np.min(n.sum(1))==0:
        raise ArithmeticError("speaker totals")
    keys=("G","D","J2","S","E","initial_D","initial_E","initial_S","initial_J2")
    store={m:[] for m in keys}
    averages={m:[] for m in keys}
    maxima=[]
    for seed in fp.PARENTS:
        arm,receipt=cr.load(seed,*args)
        if receipt!=summary["references"][seed]:
            raise ValueError("generator")
        for m in keys:
            measured=alt_joint.direct(base,arm,policies[seed][m])
            mass=np.bincount(index,weights=measured[:,0],minlength=192).reshape(12,16)
            y=independent.recompute(mass,n,multi)
            stats=measured.mean(0)
            stats[0]=y[0]
            old=summary["values"][seed][m]
            detailed=[old["J"],*old["quality"],old["net"],old["paid"],old["buys"],*old["edits"]]
            maxima.append(float(abs(stats-detailed).max()))
            store[m].append(y)
            averages[m].append(stats)
    for m in keys:
        maxima.append(float(abs(np.mean(averages[m],axis=0)-summary["means"][m]).max()))
    primary={"D-S","G-D","G-J2"}
    ancillary={"initial_D-initial_S","initial_J2-initial_D","E-S",
               "D-initial_D","J2-initial_J2","E-initial_E","S-initial_S"}
    if set(summary["contrasts"])!=primary or set(summary["diagnostics"])!=ancillary:
        raise ValueError("family")
    diffs=[]
    for name,ref in (summary["contrasts"]|summary["diagnostics"]).items():
        a,b=name.split("-")
        pair=np.array(store[a])-np.array(store[b])
        combined=pair.mean(0)
        values=combined[1:32769]
        if name in primary:
            q=independent.percentile(values,1/60)
            if (q>0)!=ref["passed"]:
                raise ArithmeticError("screen")
            diffs.append(abs(q-ref["lower"]))
        diffs.extend([abs(float(combined[0])-ref["delta"]),
                      abs(independent.percentile(values,.025)-ref["interval"][0]),
                      abs(independent.percentile(values,.975)-ref["interval"][1]),
                      abs(float(combined[32769:].min())-ref["deleted"][0]),
                      abs(float(combined[32769:].max())-ref["deleted"][1]),
                      float(abs(pair[:,0]-ref["seeds"]).max())])
    if not np.all(np.isfinite(diffs+maxima)) or max(diffs)>2e-13 or max(maxima)>2e-12:
        raise ArithmeticError((max(diffs),max(maxima)))
    full=dict(source=s.sha(__file__),report=estimate,risk_code=s.sha(independent.__file__),
              branch_code=s.sha(alt_joint.__file__),count=27*len(multi),branches=27*len(index),
              endpoints=max(diffs),measurement=max(maxima))
    print(h.save(rp.OUT/"cross.json",full),max(diffs),max(maxima),flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("report")
    opts=p.parse_args()
    os.umask(0o077)
    run(opts.report)
