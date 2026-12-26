"""Order-calibrated overlay. Unknown-class histories are collapsed on every path."""
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path
import sys
import numpy as np
from scipy import sparse
from scipy.sparse.linalg import LinearOperator, cg
from threadpoolctl import threadpool_limits

from .anchor import dataset, FIRST, K, old_only, table, score
from .fit import bp, digest, hidden, SEEDS
from .stream import measured, fresh
from .score import HERE, group, summarize
from .source import need
from .wide import load, CONTEXT

RATES = (0,1,2,4,10,20) # in units of 1/200


def api(root):
    p = root/"overlay_cut.py"
    need(sha256(p.read_bytes()).hexdigest()=="5e66726802723133801152fb49869e9ba8cbf9b14d586cf7ddd401b1256df1f6")
    sys.path.insert(0,str(root.resolve()))
    import overlay_cut
    need(Path(overlay_cut.__file__).resolve()==p.resolve())
    return overlay_cut


def collapse(x):
    a = x.copy()
    i = a.indices
    i[(CONTEXT+FIRST<=i)&(i<CONTEXT+K)] = CONTEXT
    need(np.all(np.diff(a.indptr)>0))
    # Exactly one history column precedes step and length, including at start.
    need(np.all(a[:,CONTEXT:CONTEXT+11].sum(1)==.5))
    a.has_sorted_indices = False
    a.sort_indices()
    return a


def extract(b,x,mode,w):
    if mode=="raw":
        return x
    h = hidden(x,b)
    if mode=="latent":
        return h
    if mode=="both":
        return np.column_stack((h[:,:-1],x))
    need(mode=="wide")
    return sparse.hstack([sparse.csr_matrix(h[:,:-1]),collapse(w)],format="csr")


def solve(a,y):
    target = np.eye(K)[y,FIRST:]
    rhs = a.T@target
    d = a.shape[1]
    need(np.all(a[:,-1].toarray()==1) if sparse.issparse(a) else np.all(a[:,-1]==1))
    status = []
    if sparse.issparse(a):
        reg = np.r_[np.ones(d-1),0.]
        diag = reg+np.asarray(a.power(2).sum(axis=0)).ravel()
        def product(v):
            return a.T@(a@v)+reg*v
        mat = LinearOperator((d,d),matvec=product,dtype=float)
        pre = LinearOperator((d,d),matvec=lambda v:v/diag,dtype=float)
        w = np.empty((d,K-FIRST))
        for i in range(w.shape[1]):
            it = []
            w[:,i],info = cg(mat,rhs[:,i],M=pre,rtol=1e-6,atol=0,maxiter=48,callback=lambda _:it.append(1))
            need(info>=0)
            status.append([len(it),int(info)])
        error = np.column_stack([product(v) for v in w.T])-rhs
    else:
        normal = a.T@a+64*np.eye(d)
        normal[-1,-1] -= 64
        w = np.linalg.solve(normal,rhs)
        error = normal@w-rhs
    residual = np.linalg.norm(error,axis=0)/np.linalg.norm(rhs,axis=0)
    need(np.isfinite(w).all() and np.isfinite(residual).all())
    return w,dict(status=status,residual=residual.tolist(),digest=digest((w,)))


def collect(items,b,mode,wide):
    a = [extract(b,x,mode,wide.get(j)) for j,(x,y) in items]
    stack = sparse.vstack if mode=="wide" else np.vstack
    return stack(a),np.concatenate([y for j,(x,y) in items])


def fit(mode,b,blocks,calibration,wide,lib):
    a,t = collect([(j,blocks[j]) for j in range(8,14)],b,mode,wide)
    w,record = solve(a,t)
    scores = a@w
    mu,sd = scores.mean(axis=0),scores.std(axis=0)
    need(sd.min()>0)
    cal = []
    for j in (14,15):
        ((x,y,o),take), = calibration[j]
        # Only the calibration subset of complete old dialogues determines the cut.
        keep = take&old_only(y,o)
        q = extract(b,x,mode,wide.get(j))@w
        cal.append((q,o,keep))
    cuts = {}
    for k in ("raw","scaled"):
        values = []
        for q,o,keep in cal:
            v = q if k=="raw" else (q-mu)/sd
            values.extend(np.maximum.reduceat(v.max(axis=1),o[:-1])[keep].tolist())
        cuts[k] = {r:lib.threshold(values,Fraction(r,200)) for r in RATES}
    return w,mu,sd,dict(**record,cuts=cuts,calibration=len(values))


def panel_data(panel,base):
    b,w = base
    expected,pred,lengths = [],[],[]
    for (x,y,o),mask in panel:
        keep = np.repeat(mask,np.diff(o))
        expected.append(y[keep])
        pred.append((hidden(x,b)@w[:,:FIRST]).argmax(axis=1)[keep])
        lengths.append(np.diff(o)[mask])
    return np.concatenate(expected),np.concatenate(pred),np.r_[0,np.cumsum(np.concatenate(lengths))]


def new_logits(b,w,mode,panel,wide):
    parts = []
    for j,((x,y,o),mask) in enumerate(panel,16):
        q = extract(b,x,mode,wide.get(j))@w
        parts.append(q[np.repeat(mask,np.diff(o))])
    return np.vstack(parts)


def evaluate_cut(q,old_data,cuts,lib):
    y,p,o = old_data
    old = old_only(y,o)
    ok = group(y,p,o)[:,0].astype(bool)
    need(not (ok&~old).any())
    action = q.argmax(axis=1)+FIRST
    v = q.max(axis=1)
    best = np.maximum.reduceat(v,o[:-1])
    hit = action==y
    by_class = lambda chosen:[int(np.count_nonzero(chosen&(y==k))) for k in range(FIRST,K)]
    def evaluate(use):
        prediction = np.where(use,action,p)
        rows = group(y,prediction,o)
        triggered = np.logical_or.reduceat(use,o[:-1])
        need(np.array_equal(rows[old,0],(ok&~triggered)[old]))
        loss = int(np.count_nonzero(ok & triggered))
        correct = by_class(hit&use)
        false = [int(np.count_nonzero((prediction==k)&(prediction!=y))) for k in range(FIRST,K)]
        return dict(correct=correct,false=false,lost=loss,legacy_fired=int((triggered&old).sum()),
                    all=summarize(rows),legacy=summarize(rows[old]),novel=summarize(rows[~old]))
    budgets = int(old.sum())//100
    oracle = lib.ceiling(best[ok].tolist(),v[hit].tolist(),budgets)
    mask = np.ones(len(v),bool) if oracle["all_allowed"] else v>oracle["cut"]
    check = evaluate(mask)
    need(check["lost"]==oracle["lost"] and sum(check["correct"])==oracle["hits"])
    report = {r:evaluate(np.zeros(len(v),bool) if t is None else v>t) for r,t in cuts.items()}
    need(all(sum(a["correct"])<=oracle["hits"] for a in report.values() if a["lost"]<=budgets))
    return dict(candidates=by_class(hit),budget=budgets,oracle=oracle,actual=report)


def run(prior,blocks,panels,wide,seed,old,lib):
    base,setup = measured(lambda:bp(prior,seed))
    b,_ = base
    last = old["batches"]["16"]
    need(digest(base)==last["closed"]["digest"])
    z,common = measured(lambda:panel_data(panels[16],base))
    def baseline():
        p = base
        for i in range(8,14):
            p = fresh(p,blocks[i],seed,i,epochs=1)
        return p
    six,t6 = measured(baseline)
    need(digest(six)==old["batches"]["14"]["once"]["digest"])
    data = dict(bp6=score(table(six,panels[16],False)),models={})
    time = dict(setup=setup,bp6=t6,old_panel=common)
    for mode in ("latent","raw","both","wide"):
        (w,mu,sd,record),fit_time = measured(lambda:fit(mode,b,blocks,panels,wide,lib))
        q,test_time = measured(lambda:new_logits(b,w,mode,panels[16],wide))
        record["scores"] = {}
        for k,v in (("raw",q),("scaled",(q-mu)/sd)):
            record["scores"][k] = evaluate_cut(v,z,record["cuts"][k],lib)
            got = record["scores"][k]["actual"][0]
            need(got["all"]==last["closed"]["all"])
        data["models"][mode] = record
        time[mode] = dict(fit=fit_time,projection=test_time)
    chosen = data["models"]["both"]["scores"]["scaled"]["actual"][2]
    checks = dict(covered=min(chosen["correct"])>0,
                  legacy=100*chosen["lost"]<=chosen["legacy"]["rows"],
                  new=sum(chosen["correct"])>sum(last["once"]["correct"]),
                  whole=chosen["all"]["complete"]>last["once"]["all"]["complete"])
    data["quality"] = checks
    return data,time


def experiment(root,lib):
    prior,blocks,panels = dataset(root)
    def open_wide():
        return {i:load(root,i)[0] for i in range(8,20)}
    wide,t = measured(open_wide)
    old = json.loads((HERE/"anchor.json").read_bytes())["records"]
    cost = json.loads((HERE/"anchor_cost.json").read_bytes())
    data = {}
    times = dict(wide_load=t)
    for seed in SEEDS:
        key = str(seed)
        d,c = run(prior,blocks,panels,wide,seed,old[key],lib)
        c["faster"] = c["both"]["fit"][0]<cost[key]["total"]["once"][0]
        c["passed"] = all(d["quality"].values()) and c["faster"]
        data[key],times[key] = d,c
        print("checked",seed,file=sys.stderr,flush=True)
    return data,times


if __name__=="__main__":
    with threadpool_limits(limits=1):
        s,t = experiment(Path(sys.argv[1]),api(Path(sys.argv[2])))
    Path(sys.argv[3]).write_text(json.dumps(t,indent=2,sort_keys=True)+"\n")
    print(json.dumps(s,sort_keys=True,separators=(",",":")))
