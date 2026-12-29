"""Compare explicit tree messages, first-order autograd and matrix-free PCG."""
import time
ORIGIN = time.perf_counter_ns()
import json
from pathlib import Path
import platform
import sys
from collections import Counter
import numpy as np
import torch
from suffix_inputs import LANG, SIZES, body, check, sha
from suffix_train import stream, features, pack, RADIX
from tree_fit import Tree

LAM = 8.
MAX = 512
TOL = 1e-8


def perf():
    return time.perf_counter_ns()


def gradient_fit(tree):
    # The uniform anchor is constant, including at the root.
    start = perf()
    count = torch.tensor(tree.count,dtype=torch.float64)
    size = count.sum(dim=1,keepdim=True)
    parent = torch.from_numpy(tree.parent[1:])
    diag = size+LAM*torch.tensor(tree.degree[:,None],dtype=torch.float64)
    w = torch.full_like(count,1/RADIX,requires_grad=True)
    anchor = torch.full_like(w[:1],1/RADIX)
    path = []
    for j in range(MAX+1):
        dif = w-torch.cat((anchor,w.index_select(0,parent)),dim=0)
        loss = ((0.5*size*w-count)*w).sum()+0.5*LAM*dif.square().sum()
        g, = torch.autograd.grad(loss,w)
        norm = float(g.abs().max())
        check(np.isfinite(norm),"nonfinite autograd")
        if not j or j&(j-1)==0:
            path.append([j,norm])
        if norm<=TOL or j==MAX:
            break
        with torch.no_grad():
            w.addcdiv_(g,diag,value=-1.)
    values = w.detach().numpy()
    return values,dict(iterations=j,gradient_calls=j+1,trace=path,
                       kernel_ns=perf()-start,final_internal=norm)


def cg_fit(tree):
    start = perf()
    parent = torch.from_numpy(tree.parent[1:])
    diag = torch.tensor((tree.n+LAM*tree.degree)[:,None],dtype=torch.float64)
    rhs = torch.tensor(tree.count,dtype=torch.float64)
    rhs[0] += LAM/RADIX

    def multiply(x):
        y = diag*x
        y[1:].add_(x.index_select(0,parent),alpha=-LAM)
        y.index_add_(0,parent,x[1:],alpha=-LAM)
        return y

    w = torch.full_like(rhs,1/RADIX)
    residual = rhs-multiply(w)
    z = residual/diag
    p = z.clone()
    rho = torch.sum(residual*z)
    path = []
    for j in range(MAX+1):
        norm = float(residual.abs().max())
        check(np.isfinite(norm),"nonfinite cg")
        if not j or j&(j-1)==0:
            path.append([j,norm])
        if norm<=TOL or j==MAX:
            break
        product = multiply(p)
        denominator = torch.sum(p*product)
        check(rho>0 and denominator>0,"cg breakdown")
        step = float(rho/denominator)
        w.add_(p,alpha=step)
        residual.add_(product,alpha=-step)
        z = residual/diag
        updated = torch.sum(residual*z)
        p.mul_(updated/rho).add_(z)
        rho = updated
    values = w.numpy()
    return values,dict(iterations=j,matvecs=j+1,trace=path,kernel_ns=perf()-start,
                       final_internal=norm)


def eliminate(tree):
    start = perf()
    w = tree.solve(LAM)
    return w,dict(iterations=None,passes=2,kernel_ns=perf()-start)


def verify(t,w,truth):
    err = float(np.max(np.abs(t.residual(w,LAM))))
    delta = w-truth
    dif = delta-delta[t.parent]
    dif[0] = delta[0]
    # Exact quadratic identity avoids subtracting two almost identical objectives.
    energy = 0.5*(np.sum(t.n[:,None]*delta**2)+LAM*np.sum(dif**2))
    return dict(stationarity=err,stationary=err<=TOL,
                objective=t.objective(w,LAM),gap_energy=float(energy),
                max_weight_error=float(np.max(np.abs(delta))),
                min_probability=float(w.min()),
                row_mass_error=float(np.max(np.abs(w.sum(1)-1))))


def fit(folder,refs,limit,name):
    start = perf()
    p = Path(folder)
    lang = LANG[0]
    manifest = json.loads((p/"suffix_inputs.json").read_bytes())
    texts = stream((p/(lang+".train")).read_bytes(),manifest,lang)[:limit]
    counts = Counter(k for s in texts for k in features(s))
    end_count = perf()
    record = json.loads((Path(refs)/lang/"report.json").read_bytes())["records"][SIZES.index(limit)]
    check(record["state"]==sha(pack(counts)) and record["limit"]==limit,"original")
    ready = perf()
    t = Tree(counts)
    built = perf()
    w,rec = dict(grad=gradient_fit,cg=cg_fit,direct=eliminate)[name](t)
    elapsed = perf()
    rec.update(name=name,n=limit,events=int(t.n.sum()),nodes=t.size,receipt=record["state"],
               parsing_and_count_ns=end_count-start,verify_receipt_ns=ready-end_count,
               graph_ns=built-ready,fit_ns=elapsed-start)
    return rec,t,w


def run(folder,refs):
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    first = perf()
    allrows = []
    for k,limit in enumerate(SIZES[:3]):
        order = ["direct","grad","cg"]
        rows = {}
        for name in order[k:]+order[:k]:
            rec,t,w = fit(folder,refs,limit,name)
            print(limit,name,t.size,rec["kernel_ns"],rec["iterations"],file=sys.stderr,flush=True)
            rows[name] = (rec,w)
        truth = rows["direct"][1]
        t.verify(truth,LAM)
        for rec,w in rows.values():
            start = perf()
            rec.update(verify(t,w,truth))
            rec["verification_ns"] = perf()-start
            rec["fit_and_verify_ns"] = rec["fit_ns"]+rec["verification_ns"]
            allrows.append(rec)
    return dict(profile="tree-fit-1",torch=str(torch.__version__),numpy=np.__version__,
                python=platform.python_version(),machine=platform.machine(),threads=torch.get_num_threads(),
                startup_ns=first-ORIGIN,through_all_ns=perf()-ORIGIN,penalty=LAM,
                tolerance=TOL,maximum=MAX,results=allrows,full_network=False)


if __name__=="__main__":
    sys.stdout.buffer.write(body(run(*sys.argv[1:])))
