"""POST HOC. Bounds for a static two-word sign correction on the original clock.

Does not propose an edit. Uses both posterior laws to ask what is impossible.
The rows, including the posterior classification of each row, are frozen binary64.
"""
from policy import (np, F, worlds, BASE, MODEL, CTX, OWN, context, codec, orbit, tree,
                    inputs, evidence, weight, likelihoods, HERE, json, itertools,
                    sha256, Counter)
from experiment import E6
from assessment import TEST, hash_file
from scipy.spatial import ConvexHull
import multiprocessing as mp

EPS=1.e-10
RAD=.625


def rows(args):
    p,stress=args
    records=[]
    keys={}
    for q in orbit(p,stress):
        for path,state,label,pred in tree(q):
            if not weight(q,path):
                continue
            key=evidence(state)
            k=keys.setdefault(key,len(keys))
            direction=1 if label==5 else -1
            h=inputs(q,state,pred)
            assert direction*pred["logit"]>0
            records.append(np.r_[h*direction,abs(pred["logit"]),direction,k])
    x=np.asarray(records)
    return x, list(keys), p


def join(records,second):
    result=[]
    for x,keys,p in records:
        k=x[:,51].astype(int)
        target=likelihoods(OWN,p,keys)[k,1]
        other=likelihoods(second,p,keys)[k,1]
        assert np.min(abs(target-.5))>1.e-9 and np.min(abs(other-.5))>1.e-9
        sign=x[:,50]
        beneficial=(sign*(target-.5)<0)&(sign*(other-.5)<0)
        result.append(np.c_[x[:,:50],beneficial])
    return np.vstack(result)


def exact_margin(h,g,a,b,c,d,u,v):
    # Nonnegative weights may be approximate. Evaluate residual in exact fractions.
    pf=F(float(u))
    qf=F(float(v))
    residual=sum(abs(F(float(t))-pf*F(float(x))-qf*F(float(y)))
                 for t,x,y in zip(h,a,b))
    lower=F(float(g))-pf*F(float(c))-qf*F(float(d))-F(5,8)*residual
    return lower


def bound(A,c,H,g):
    """Certify g_j + H_j delta for all A_i delta >= -c_i and ||delta||_inf<=5/8."""
    box=np.vstack([np.eye(2),-np.eye(2)])
    a=np.vstack((A,box))
    c=np.r_[c,[RAD]*4]
    poly=a/c[:,None]
    hull=ConvexHull(poly).vertices
    order=np.arctan2(poly[hull,1],poly[hull,0])
    ix=hull[np.argsort(order)]
    k=np.searchsorted(np.sort(order),np.arctan2(H[:,1],H[:,0]))
    left=ix[k-1]
    right=ix[k%len(ix)]
    P=a[left]
    Q=a[right]
    det=P[:,0]*Q[:,1]-P[:,1]*Q[:,0]
    assert np.min(det)>0.
    u=np.maximum((H[:,0]*Q[:,1]-H[:,1]*Q[:,0])/det,0.)
    v=np.maximum((H[:,1]*P[:,0]-H[:,0]*P[:,1])/det,0.)
    margins=[exact_margin(h,b,p,q,t,r,m,n) for h,b,p,q,t,r,m,n in
             zip(H,g,P,Q,c[left],c[right],u,v)]
    return margins


def scan(protected,good):
    H,g=good[:,:49],good[:,49]
    A=protected[:,:49]
    c=np.nextafter(protected[:,49]+EPS,np.inf)
    # A small subset suffices if the exact lower bounds are positive.
    order=np.argsort(c)
    stats=Counter()
    minimum=None
    by_pair=[]
    for pair in itertools.combinations(range(49),2):
        a=A[:,pair]
        h=H[:,pair]
        for n in [128,len(A)]:
            sel=order[:n]
            margins=bound(a[sel],c[sel],h,g)
            pending=[i for i,m in enumerate(margins) if m<=F(EPS)]
            if not pending:
                break
        if n==len(A):
            stats["full_table_needed"]+=1
        if pending:
            stats["unresolved_supports"]+=1
        else:
            stats["certified_supports"]+=1
        stats["unresolved_targets"]+=len(pending)
        stats["certified_targets"]+=len(g)-len(pending)
        by_pair.append([pair,pending])
        item=min(margins)
        if item>F(EPS) and (minimum is None or minimum>item):
            minimum=item
    return dict(beneficial_stress=len(good),protected=len(protected),
                counts=stats,unresolved_digest=sha256(codec.canonical(by_pair)).hexdigest(),
                min_certified_support_margin=float(minimum) if minimum else None)


def run():
    pins={f:hash_file(HERE/f) for f in ("results.json","dual_limit.py","assessment.py","policy.py")}
    previous=json.loads((HERE/"results.json").read_text())
    for f in ("assessment.py","policy.py"):
        assert previous["source_pins"][f]==pins[f]
    samples=worlds.sample(TEST,256,"act_confirm")
    with mp.get_context("fork").Pool(2) as pool:
        plans=[pool.map(rows,[(p,stress) for p in samples]) for stress in (False,True)]
    second=context.load_independent(codec.decode(E6)["nominal_raw"],31)
    iid,stress=[join(items,second) for items in plans]
    for key,records in [("iid",iid),("stress",stress)]:
        stats=previous["panels"][key]["posthoc_single_word"]
        assert stats["beneficial"]==int(records[:,50].sum())
        assert len(records)-stats["beneficial"]==stats["forbidden"]
    good=stress[stress[:,50]>0]
    protected=stress[stress[:,50]==0]
    joint=np.vstack((protected,iid[iid[:,50]==0]))
    return dict(role="evaluation_only",pins=pins,
                stress_only=scan(protected,good),joint=scan(joint,good))


if __name__=="__main__":
    print(json.dumps(run(),indent=1))
