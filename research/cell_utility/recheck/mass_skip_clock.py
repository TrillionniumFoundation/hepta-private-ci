"""Measure short circuit and fallback end-to-end on resident input batches."""
from time import perf_counter_ns as stamp
from statistics import median
from pathlib import Path
import json
import sys
import numpy as np
from .mass_preserve import fit,prepare
from .mass_preserve_clock import rotate
from .mass_cross import archive
from .mass_skip import compile_head
from .mass_inputs import need,code
from .mass_score import decision

Arms = [("H",m) for m in ("full","shared","short","mixed")]
Arms += [(k,m) for k in ("Bfix","train") for m in ("full","short")]


def serve(engine,mode,q,size):
    if size>=len(q):
        result,counts = engine.query(q,mode)
        return result,counts[:2]
    result = np.empty(len(q),dtype=np.int64)
    n,r = 0,0
    for i in range(0,len(q),size):
        part,c = engine.query(q[i:i+size],mode)
        n += c[0]
        r += c[1]
        result[i:i+size] = part
    return result,(n,r)


def run(root):
    locked = json.loads(Path(__file__).with_name("mass_preserve.json").read_bytes())
    x,p,sets,panels = archive(root)
    ix,y = sets[7]
    x,old,q = x[ix],panels[0],panels[-1]
    cached = {k:prepare(k,old) for k in ("H","Bfix","train")}
    def new(k,m,cold):
        cache = prepare(k,old) if cold else cached[k]
        model = fit(k,x,y,p,old,cache)
        return compile_head(model,p,y,m=="mixed")
    stored = [new(k,m,False) for k,m in Arms]
    def trial(i,state,size):
        k,m = Arms[i]
        a = stamp()
        z = stored[i] if state=="query" else new(k,m,state=="cold")
        b = stamp()
        pick,(n,r) = serve(z,m,q,size)
        c = stamp()
        need(decision(pick)==locked["stamps"][k+"+"][-1],"mismatch "+k+" "+m)
        need(n==(1990 if m in ("full","shared") else 1242) and
             r==(65 if m=="mixed" else 0),"counts")
        return [i,b-a,c-b,c-a,n,r]
    log = {}
    indices = list(range(len(Arms)))
    for state,size in [("cold",1990),("cached",1990)]+[
            ("query",b) for b in (1990,256,32,4,1)]:
        rows = []
        for i in range(-2,16):
            one = [trial(j,state,size) for j in rotate(indices,i)]
            if i>=0:
                rows.append(one)
        grid = np.array([sorted(r) for r in rows])
        med = np.median(grid[:,:,1:4],axis=0)
        paired = []
        for a,b in [(0,1),(1,2),(2,3),(0,3),(4,5),(6,7),(5,3),(7,3)]:
            r = grid[:,a,3]/grid[:,b,3]
            paired.append([a,b,median(r.tolist()),int((r>1).sum())])
        log[state+"_"+str(size)] = dict(log=rows,medians=med.tolist(),comparisons=paired)
    return dict(arms=Arms,tests=log)


if __name__=="__main__":
    print(code(run(sys.argv[1])))
