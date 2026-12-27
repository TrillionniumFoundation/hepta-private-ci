"""Post-lock evaluation. Each fit starts fresh. Inputs are already resident in memory."""
import json
import platform
from itertools import permutations
from pathlib import Path
import sys
from time import perf_counter_ns as wall,process_time_ns as cpu
import numpy as np
from .mass_direct import fit,values,best,targets,select
from .mass_inputs import data,admit,need,N,D,T,code
from .mass_grid import select_bp,candidate
from .mass_baselines import predict,train
from .mass_score import comparison,decision,choice,HERE


def unit(x):
    return x/np.linalg.norm(x,axis=1)[:,None]


def solve(z,y):
    a = unit(z)
    return np.linalg.solve(a.T@a+.25*np.eye(a.shape[1]),a.T@targets(y,.5))


def apply(w,x):
    return best(unit(x)@w)


def timed(f):
    a = cpu()
    t = wall()
    value = f()
    elapsed = wall()-t
    used = cpu()-a
    return value,[elapsed,used]


def run(root):
    spec = choice(root)
    def read(n):
        return json.loads((HERE/f"mass_{n}.json").read_bytes())
    direct,bp,old = read("choice"),read("grid"),read("score")
    need(spec==["unit",.25,.5] and all(direct[k]==bp[k] for k in ("features","accepted_rows")),"input")
    checks = []
    for i in range(12):
        for tag in (("direct","bp") if i%2==0 else ("bp","direct")):
            def sweep():
                if tag=="bp":
                    return select_bp(root)
                a,b,c,_,e,_ = data(root)
                return select(a,b,c,e)
            out,cost = timed(sweep)
            need(code(out)==code(bp if tag=="bp" else direct),"search")
            checks.append([tag,*cost])
    x,y,lang,owner,flags,_ = data(root,True)
    ix,labels = admit(y,lang,flags)
    z = x[ix]
    bp_spec = bp["choice"][0]
    def build(k):
        if k=="chosen":
            return candidate(z,labels,*bp_spec)
        if k=="dual":
            return fit(z,labels,spec)
        if k=="primal":
            return solve(z,labels)
        return train(z,labels,k,owner)

    def use(k,model,x0):
        if k=="dual":
            return best(values(model,x0))
        if k=="primal":
            return apply(model,x0)
        return predict(model,x0,"bp" if k=="chosen" else k,owner)

    methods = ("bp","ridge","primal","dual","chosen")
    fixed = {}
    volume = {}
    for k in methods:
        obj = build(k)
        fixed[k] = use(k,obj,x)
        volume[k] = int(sum(a.nbytes for a in obj if isinstance(a,np.ndarray))
                        if k in ("bp","chosen","dual") else obj.nbytes)
        if k!="chosen":
            key = "selected_15_7" if k in ("dual","primal") else "center_m_15_7_"+k
            need(decision(fixed[k])==old["rows"][key]["decision"],"replay "+k)
        else:
            need(int((fixed[k][N:D]==y[N:D]).sum())==bp["choice"][1],"selected model")
    t = x[D:]
    times = []
    for i in range(20):
        order = methods if (i//5)%2==0 else methods[::-1]
        j = i%5
        for k in order[j:]+order[:j]:
            model,training = timed(lambda:build(k))
            pred,inference = timed(lambda:use(k,model,t))
            need(np.array_equal(pred,fixed[k][D:]),"test shape")
            times.append([k,*training,*inference])
    new = (np.arange(T)>=D)&(lang>=4)
    hold = {k:(pred[new]==y[new]).reshape(232,6) for k,pred in fixed.items()}
    cmp = comparison(hold["primal"],hold["chosen"])
    return dict(methods=methods,commands=times,sweeps=checks,bytes=volume,
                environment=[platform.machine(),platform.python_version(),np.__version__],
                bp=bp_spec,per_language={k:a.sum(0).tolist() for k,a in hold.items()},
                traces={k:decision(a) for k,a in fixed.items()},vs_selected_bp=cmp,
                quality=min(cmp["languages"])>=0)


if __name__=="__main__":
    print(code(run(sys.argv[1])))
