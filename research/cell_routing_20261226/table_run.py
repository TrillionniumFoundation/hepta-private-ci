"""Compare compiled HIA learning rules on the same data and decoder."""
from collections import Counter, defaultdict
from hashlib import sha256
import json
from math import fsum
from statistics import median
from time import perf_counter_ns
import sys

from native_checks import check
from native_entry import WordMachine
from native_reference import WordFrame, ring, score, host
from table_check import Table, optimum, direct, prior, table


def finish(v, edges):
    xs = {i for i,j in edges}
    ys = {j for i,j in edges}
    if (len(set(edges))!=v-1 or len(xs)!=v-1 or len(ys)!=v-1 or
            not (xs|ys)<=set(range(v))):
        raise ValueError("a unique permutation completion is unavailable")
    # Deliberately declared structural assumption, with no access to the withheld label.
    a, = set(range(v))-xs
    b, = set(range(v))-ys
    return edges+((a,b),)


def sequence(edges, seed, steps=24):
    m = dict(edges)
    out = []
    for _ in range(steps):
        seed = m[seed]
        out.append(seed)
    return tuple(out)


def objective(weights, rows, v):
    return 0.5*fsum((score(weights, x*v, (v+k)*v, v) - int(k==y))**2
                    for x,y in rows for k in range(v))


def trial(bp, closed):
    methods = ["random_bp","matched_bp","direct"]
    stream = sha256()
    results = {}
    timing = defaultdict(list)
    error = defaultdict(list)
    tests = 0
    for repeat in (1,128):
        for sample in ("full","partial","assume_permutation"):
            for seed in range(32):
                cycle, all_edges, random = ring(seed)
                observed = all_edges[:-1]
                last = cycle[-1]
                other = observed+((last, cycle[1]),)
                exposure = {"full":all_edges, "partial":observed,
                            "assume_permutation":finish(8,observed)}[sample]
                worlds = [("cycle",all_edges)] if sample=="full" else [("cycle",all_edges),("other",other)]
                check(observed==other[:-1],"paired task")
                pos = seed%3
                for name in methods[pos:]+methods[:pos]:
                    arm = f"{repeat}_{sample}_{name}"
                    initial = random if name=="random_bp" else prior(8)
                    frame = WordFrame(8,8,initial,exposure*repeat,24,cycle[0])
                    engine = closed if name=="direct" else bp
                    ref = direct if name=="direct" else host
                    start = perf_counter_ns()
                    result = engine(frame)
                    ns = perf_counter_ns() - start
                    timing[arm].append(ns)
                    check(result[0]==0 and (engine is ref or result==ref(frame)), ("training", arm,seed))
                    tests += 1
                    stream.update(result[1])
                    weights, first_from_batch = frame.parse(result[1])
                    loss = objective(weights, exposure, 8)/len(exposure)
                    if name=="direct":
                        check(loss==0., "exact fit")
                    error[arm].append(loss)
                    for i,x in enumerate(cycle):
                        f = WordFrame(8,8,weights,(),24,x)
                        # State-only inference is intentionally shared by both methods.
                        out = bp(f)
                        check(out[0]==0 and (bp is host or out==host(f)), "rollout")
                        tests += 1
                        stream.update(out[1])
                        after, seq = f.parse(out[1])
                        check(weights==after and (i!=0 or first_from_batch==seq), "inference")
                        for world, edges in worlds:
                            key = arm+"_"+world
                            item = results.setdefault(key,Counter())
                            true = sequence(edges,x)
                            item["correct_full"] += int(seq==true)
                            item["correct_last"] += int(x==last and seq[0]==true[0])
                            item["first"] += int(seq[0]==true[0])
                            item["embedding_changes"] += int(i==0 and weights[:64]!=initial[:64])
                            item["output_changes"] += int(i==0 and weights[64:]!=initial[64:])
    conflict = []
    for lessons in [((0,1),(0,2))*31, ((0,2),(0,2),(0,1))*41,
                    ((0,1),(0,0),(1,3),(1,3),(1,1),(1,2))*32]:
        f = table(4,lessons,1)
        got = closed(f)
        expected = direct(f)
        check(got==expected, "conflict")
        fitted, pred = f.parse(got[1])
        opt = optimum(f.v, lessons)[1]
        actual = objective(fitted, lessons, f.v)
        check(abs(float(opt)-actual)<1e-11, "irreducible error")
        conflict.append(dict(rows=len(lessons), first=pred[0], exact_min=str(opt), loss=actual))
    summary = {k:dict(min=min(v), median=median(v), max=max(v), total=sum(v), samples=len(v))
               for k,v in timing.items()}
    return dict(calls=tests, conflicts=conflict, digest=stream.hexdigest(), outcomes=results,
                training_loss={k:fsum(v)/len(v) for k,v in error.items()}, elapsed_ns=summary,
                compiled=None if bp is host else [bp.image,closed.image])


if __name__=="__main__":
    runners = (host,direct) if len(sys.argv)==1 else (WordMachine(sys.argv[1]),Table(sys.argv[2]))
    print(json.dumps(trial(*runners),sort_keys=True,separators=(",",":")))
