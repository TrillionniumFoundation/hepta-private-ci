"""Finite direct least-squares and bounded protected edits on the old panel only."""
from collections import Counter
from types import ModuleType
from scipy.spatial import cKDTree
from hashlib import sha256
import sys
import numpy as np

Q, M, R, LAMBDA = 4096, .125, 8, 1/512
PINS = {
    "mergeable_readout":"f5c411891252fefcfd92bcfc1de9ace67123e0fb2e8ce8ad68ade0730091c7d9",
    "summary_transport":"6af2dbf452d6e2f81ec947b970160b3207368404532717830608d75ac30e18cf",
    "margin_readout":"92f299f2ebc53e6447cf6d62be6e88943d94749a3ae8b90a2a443bff6deb9cd1",
}


def need(ok,msg):
    if not ok:
        raise ValueError(msg)


def bind(root):
    modules = []
    for name,pin in PINS.items():
        path = root/(name+".py")
        raw = path.read_bytes()
        need(sha256(raw).hexdigest()==pin and name not in sys.modules,"PF source")
        m = ModuleType(name)
        m.__package__ = ""
        m.__file__ = str(path)
        sys.modules[name] = m
        exec(compile(raw,str(path),"exec"),m.__dict__)
        modules.append(m)
    return modules


# Feature 0 is a bias. The two end cepstra and early hiss become contrasts.
T = np.eye(32)
for j in range(6):
    T[1+j%3,16+j] = -1
T[15,22] = -1


def design(records):
    Z = np.asarray([r["z"] for r in records],dtype=np.int64)
    X = Z @ T.astype(np.int64)
    need(X.shape==(len(records),32) and np.max(abs(X))<=2*Q, "design")
    return Z,X


def quant(w):
    need(w.shape==(2,32) and np.max(abs(w.sum(axis=0)))<1e-10,"gauge")
    q = np.rint(Q*w[0]).astype(np.int64)
    need(np.max(abs(q))<=65536, "quantized weight")
    return q


def recover(modules,z,target,idx,coord,arms):
    mg,tr,mr = modules
    y = target[idx]
    p = int(y.sum())
    need(0<p<len(y),"training classes")
    scale = (1/np.sqrt(2*np.where(y,p,len(y)-p)))[:,None]
    a = z[idx]*scale/Q
    d = np.where(y[:,None],np.array([.5,-.5]),np.array([-.5,.5]))*scale
    block = [tr.augmented_leaf(a[k,:16],a[k,16:],d[k],idx[k],coord)
             for k in np.array_split(np.arange(len(idx)),3)]
    summary = mg.merge(mg.merge(block[0],block[1]),block[2])
    result,diag = {},dict(n=len(y),positive=p,compressed_bytes=int(summary.r.nbytes+summary.rhs.nbytes+8))
    for name,mask in arms.items():
        transform = T.copy()
        transform[:,mask] = 0
        mapped,execution = tr.transport_augmented(summary,transform[:16],transform[16:].T,
            source_coordinate_id=coord,target_coordinate_id=coord+"/"+name)
        w,status = tr.ridge_recover(mapped,LAMBDA)
        direct = np.linalg.lstsq(np.vstack([a@transform,np.sqrt(LAMBDA)*np.eye(32)]),
            np.vstack([d,np.zeros((32,2))]),rcond=None)[0].T
        delta = float(np.max(abs(direct-w)))
        need(delta<1e-9 and np.linalg.norm(w)<=16.000001,"direct comparison")
        need(np.array_equal(quant(w),quant(direct)), "Q12 transport difference")
        result[name] = w
        diag[name] = dict(max_delta=delta,objective=status["objective"],norm=float(np.linalg.norm(w)),
                          transform=execution["transform_f64le_sha256"],field=mr.field_identity(w))
    return result,diag


def edits(mr,w,X,labels,old,repair):
    F = X/Q
    start = F@w[0]
    pos = [i for i in repair if labels[i] and 2*start[i]>=M]
    neg = [i for i in repair if not labels[i] and start[i]>0]
    targets,anchors,classes = [],[],set()
    for i in sorted(neg,key=lambda j:(-start[j],j)):
        if old[i] not in classes and pos:
            targets.append(i)
            classes.add(old[i])
            anchors.append(min(pos,key=lambda j:(np.linalg.norm(X[i]-X[j]),j)))
        if len(targets)==4:
            break
    anchors = sorted(set(anchors))
    result = {}
    for protected in (False,True):
        current = w
        lock,done = list(anchors),[]
        log = []
        budget = 1.
        for i in targets:
            if budget<=1e-12:
                log.append("budget")
                continue
            basis = None
            if protected:
                u,s,_ = np.linalg.svd(F[lock].T,full_matrices=False)
                basis = u[:,s>s.max()*1e-12]
                distance = np.linalg.norm(F[anchors]-F[i],axis=1)
                if np.any(np.sqrt(2)*(np.linalg.norm(current)+budget)*distance <
                          2*(F[anchors]@current[0])+M-1e-10):
                    log.append("impossible_gap")
                    continue
            try:
                l,r,audit = mr.minimum_margin_patch(current,F[i],1,M,
                    protected_basis=basis,max_update_norm=budget)
            except ValueError as e:
                if str(e) not in ("minimum edit exceeds the supplied update budget",
                                  "no numerically resolved feature direction outside the protected span"):
                    raise
                log.append("unavailable")
                continue
            after = mr.apply_margin_patch(current,l,r,expected_field_sha256=audit["base_field_sha256"])
            q = quant(after)
            if 2*(X[i]@q)>-M*Q*Q/2:
                log.append("Q12_reject")
                continue
            if protected:
                need(float(np.max(abs((after-current)@F[lock].T))) < 1e-9,"basis drift")
                if np.any(X[anchors]@q<=0) or (done and np.any(X[done]@q>=0)):
                    log.append("protected_vote_drift")
                    continue
                lock.append(i)
            current = after
            budget -= audit["update_frobenius_norm"]
            log.append("edit" if audit["update_frobenius_norm"] else "satisfied")
            done.append(i)
        wq = quant(current)
        diffs = X[anchors]@(wq-quant(w))
        result["protected" if protected else "free"] = (current,dict(
            targets=len(targets),anchors=len(anchors),outcomes=dict(Counter(log)),
            used_norm=1.-budget,protected_vote_flips=int(np.sum(X[anchors]@wq<=0)),
            max_protected_tick_drift=int(np.max(abs(diffs),initial=0)),
            unresolved=int(np.sum(X[targets]@wq>=0)),field=mr.field_identity(current)))
    return result,anchors


def ambiguity(X,labels):
    # Both endpoints of every opposite-label pair with overlapping perturbation boxes.
    hits = np.zeros(len(labels),bool)
    for a in (False,True):
        d = cKDTree(X[labels!=a]).query(X[labels==a],p=np.inf,k=1)[0]
        hits[labels==a] = d<=2*R
    return hits


def guard(wq, X, hits):
    return 1 + int(R*np.sum(abs(wq)) + np.max(X[hits]@wq,initial=0))


def fit(modules,records,buckets,truth,coord):
    z,x = design(records)
    old = np.asarray([r["old"][0] for r in records])
    usable = (old>=0)&(z[:,0]==Q)
    b = np.asarray(buckets)
    base = np.flatnonzero(usable & (b>=2))
    repair = np.flatnonzero(usable & (b==1))
    allidx = np.flatnonzero(usable & (b!=0))
    labels = np.zeros(len(records),bool)
    for i in allidx:
        labels[i] = truth[i]==old[i]
    w,initial = recover(modules,z,labels,base,coord+"/base",{"initial":[]})
    complete,joint = recover(modules,z,labels,allidx,coord+"/all",
        dict(static=slice(16,None),no_votes=slice(23,27),no_bank=slice(30,32),joint=[]))
    w.update(complete)
    details = {}
    changed,anchors = edits(modules[2],w["initial"],x,labels,old,repair)
    for name,(field,proof) in changed.items():
        w[name] = field
        details[name] = proof
    hits = ambiguity(x[allidx],labels[allidx])
    arms = {name:[quant(field).tolist(),1] for name,field in w.items()}
    arms["guarded"] = [arms["protected"][0],guard(quant(w["protected"]),x[allidx],hits)]
    details["guarded_anchor_abstentions"] = int(np.sum(x[anchors]@quant(w["protected"]) < arms["guarded"][1]))
    return dict(arms=arms,details=details,repair_rows=len(repair),ambiguity_rows=int(hits.sum()),
                initial=initial,joint=joint,pins=PINS,coordinate=coord)
