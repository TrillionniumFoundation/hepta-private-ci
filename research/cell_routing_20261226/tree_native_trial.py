"""Fixed reverse-order A/B/C evaluation at all source sizes."""
import json
import sys
import time
from pathlib import Path
import numpy as np
from suffix_inputs import LANG, SIZES, body, sha, check
from tree_fit import Tree,levels
from tree_score import load_panel,score
from tree_native import Native,IMAGE,encode,descending

CLOCK = time.perf_counter_ns
PRIOR = "2f49d4ce1957354e6237441adc4742b109d3c27d375ed284efb9566709a62d68"


def store(p,record):
    with p.open("xb") as f:
        f.write(body(record))


def trial(image,folder,receipts,panel,prior,dest):
    dest = Path(dest)
    dest.mkdir()
    prior = Path(prior)
    old = (prior/"run.json").read_bytes()
    check(sha(old)==PRIOR,"batched reference manifest")
    meta = json.loads(old)
    _,texts = load_panel(panel)
    start = CLOCK()
    machine = Native(image)
    loaded = CLOCK()
    store(dest/"begin.json",dict(image=IMAGE,prior=PRIOR))
    stages = []
    before = CLOCK()
    for stage,(n,groups) in enumerate(levels(folder,receipts)):
        formed = CLOCK()
        trees = [Tree(g) for g in groups]
        ready = CLOCK()
        calls = []
        weights = {name:[] for name in "AB"}
        for j,(lang,t) in enumerate(zip(LANG,trees)):
            shift = (stage+j)%3
            names = "ABC"[shift:]+"ABC"[:shift]
            previous = {}
            for rep,pattern in enumerate((names,names[::-1])):
                results = {}
                kernel = {}
                for name in pattern:
                    st = CLOCK()
                    if name=="A":
                        val = descending(t,8)
                    elif name=="B":
                        val = machine.solve(encode(t,8))
                    else:
                        val = t.solve(8.)
                    stop = CLOCK()
                    kernel[name] = stop-st
                    results[name] = val
                digest = {a:sha(w.astype("<f8",copy=False).tobytes()) for a,w in results.items()}
                valid = digest["A"]==digest["B"] and (not previous or previous==digest)
                err = float(abs(results["C"]-results["B"]).max())
                out = dict(n=n,lang=lang,rep=rep,order=pattern,elapsed_ns=kernel,
                           digest=digest,nodes=t.size,events=int(t.n.sum()),matched=valid,
                           max_batched_error=err,gradient={})
                for name,w in results.items():
                    out["gradient"][name] = float(np.max(np.abs(t.residual(w,8.))))
                store(dest/f"{n}-{j}-{rep}.json",out)
                print(n,j,pattern,kernel,valid,err,flush=True)
                check(valid and err<2e-13,"reference")
                for w in results.values():
                    t.verify(w,8.)
                previous = digest
                calls.append(out)
            for name in weights:
                weights[name].append((t,results[name]))
        assessments = {}
        for name in weights:
            v0 = CLOCK()
            y,free = score(weights[name],texts)
            v1 = CLOCK()
            assessments[name] = dict(scores=sha(y.astype("<f8").tobytes()),
                       generated=sha(free.astype("u1").tobytes()),elapsed_ns=v1-v0)
        row, = [r for r in meta["records"] if r["size"]==n and r["arm"]=="joint8"]
        saved = (prior/f"{n}-joint8.bin").read_bytes()
        check(sha(saved)==row["score_digest"],"prior scores")
        baseline = np.frombuffer(saved,dtype="<f8").reshape(-1,5)
        compare = dict(n=n,read_and_count_ns=formed-before,graph_ns=ready-formed,
                       calls=calls,host_scoring=assessments,
                       max_score_gap=float(abs(baseline[:,:2]-y[:,:2]).max()),
                       different_discrete=np.count_nonzero(baseline[:,2:]!=y[:,2:],axis=0).tolist(),
                       previous_generator_equal=row["free_digest"]==assessments["B"]["generated"])
        store(dest/f"{n}.json",compare)
        check(all(assessments["A"][k]==assessments["B"][k] for k in ("scores","generated")),
              "inference agreement")
        stages.append(compare)
        print(n,"host comparison",compare["max_score_gap"],compare["different_discrete"],
              compare["previous_generator_equal"],flush=True)
        del weights,trees,results,baseline
        before = CLOCK()
    check([s["n"] for s in stages]==list(SIZES),"incomplete")
    total = {a:[sum(v["elapsed_ns"][a] for s in stages for v in s["calls"] if v["rep"]==i)
                for i in (0,1)] for a in "ABC"}
    return dict(schema="tree-HTR1-comparison-v1",image=IMAGE,load_ns=loaded-start,
                elapsed_ns=CLOCK()-start,stages=stages,solve_ns_per_pass=total,
                prior=PRIOR,native_generation=False,full_network=False)


if __name__=="__main__":
    result = trial(*sys.argv[1:])
    store(Path(sys.argv[-1])/"tree_native_trial.json",result)
    print(result["solve_ns_per_pass"])
