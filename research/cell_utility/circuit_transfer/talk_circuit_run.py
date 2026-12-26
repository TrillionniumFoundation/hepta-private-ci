"""Fresh residuals, independent dense reference, and timing for the circuit."""
import sys
from pathlib import Path
from time import process_time_ns

import numpy as np

from talk_circuit import Circuit,Local,METHODS,certify,radius
from talk_compact import assess
from talk_cover import OPTIONS,SUBSET
from talk_data import need
from talk_fit import wire
from talk_lex import assemble,design
from talk_words import joint,system


def inputs(cache,words):
    data,cutoff = assemble(cache,words,False)
    all_x = design(data,2048,False)
    known = data.sources<cutoff
    return (all_x[known],data.labels[known],data.sources[known],
            all_x[~known],data.labels[~known])


def exercise(train,y,source,z,truth,penalty=64,steps=(1,2,4,8,16,32,64)):
    start = process_time_ns()
    g,b,active = system(train,y)
    w = joint(g,b,penalty)
    full_cpu = process_time_ns()-start
    table = SUBSET[np.ix_(active,OPTIONS[4])]
    base = z@w
    target = (base.argmax(axis=1),(base@table).argmax(axis=1))
    def measure(which):
        return assess((active[which[0]],OPTIONS[4][which[1]]),truth)
    del g,b
    t = process_time_ns()
    parts = [Local(train[source==i],y[source==i],active) for i in np.unique(source)]
    model = Circuit(parts,penalty)
    setup_cpu = process_time_ns()-t
    lengths = radius(z,model.mean)
    times = dict(full=full_cpu,setup=setup_cpu)
    report = dict(receivers=z.shape[0],exact=measure(target),cost=model.count(),solvers={})
    for method in METHODS:
        profile = {}
        values = {}
        for i,q,elapsed in model.solve(method,steps=steps):
            t = process_time_ns()
            diff = q-w[:-1]
            delta = train[:,:-1]@diff-model.mean@diff
            energy = (np.sum(delta**2)+penalty*np.sum(diff**2))**.5
            res = model.b-model.mul(q)
            relative = np.linalg.norm(res)/np.linalg.norm(model.b)
            score = z@model.restore(q)
            budget = score@table
            selected = (score.argmax(axis=1),budget.argmax(axis=1))
            # In exact arithmetic, ||A^-1||_2 <= 1/penalty. The floating comparison
            # below is checked against a separate reference, not a rounding proof.
            answers = []
            for predicted,r,ref in ((score,res,target[0]),(budget,res@table,target[1])):
                epsilon = np.outer(lengths,np.linalg.norm(r,axis=0)/penalty)
                cert = certify(predicted,epsilon,ref)
                need(cert["false"] == 0)
                answers.append(cert)
            values[str(i)] = dict(residual=float(relative),energy=float(energy),
                                  decisions=answers,**measure(selected))
            profile[str(i)] = [elapsed,process_time_ns()-t]
        report["solvers"][method] = values
        times[method] = profile
    return report,times


if __name__=="__main__":
    r,t = exercise(*inputs(*sys.argv[1:3]))
    Path(sys.argv[3]).write_text(wire(t))
    print(wire(r),end="")
