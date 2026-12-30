"""Supplementary synthetic transport by exact coordinate conjugacy, with no task data."""
from itertools import permutations
import numpy as np
if __package__:
    from .proof import digest,mx,publish,require,s
else:
    from proof import digest,mx,publish,require,s
import sys


def permutation(order):
    """New slot i carries old slot order[i]."""
    a=np.asarray(order)
    if a.shape!=(7,) or a.dtype.kind not in "iu" or not np.array_equal(np.sort(a),np.arange(7)):
        raise ValueError("expected a permutation of seven slots")
    return np.eye(7)[a]


def compile_for(roles,edges):
    """Return arrays in a new layout. Roles include the out-of-domain channel."""
    r,t=permutation(roles),permutation(edges)
    k,p=s.matrices()
    o,a=(np.array(s.W[key]) for key in ("object","action"))
    return dict(K=t@k@t.T,P=r@p@t.T,object=t@o@r.T,action=t@a@r.T)


def run_graph(q,counts,weights):
    """Apply assigned weights. The independent source, gate and decoder share scalar rates."""
    w=s.W
    m=s.dynamics._flow(w["input"]*q,w["clock"],counts).mean(axis=2)
    g=1/(1+np.exp(-w["slope"]*(q-w["threshold"])))-1/(1+np.exp(w["slope"]*w["threshold"]))
    a,o=weights["action"].T,weights["object"].T
    z=w["product_gain"]*((m@o)*(g@a)+(m@a)*(g@o))
    reach=np.zeros((counts[0],7))
    hidden,read=np.empty_like(z),np.empty_like(z)
    start=0
    for n in counts:
        sl=slice(start,start+n)
        reach,read[sl]=s.transition(reach[:n],z[sl],weights["K"],weights["P"])
        hidden[sl]=reach
        start+=n
    u=w["input"]*q+w["return"]*read
    token=4*s.dynamics._flow(u,w["clock"],counts).mean(axis=2)
    return token,z,hidden,read,u,s.dynamics._pool(token,counts)


def check_layouts():
    # Each group separately generates the direct product. Test each element of both groups.
    standard=tuple(range(7))
    source=compile_for(standard,standard)
    n=0
    for other in permutations(standard):
        for roles,edges in ((standard,other),(other,standard)):
            r,t=permutation(roles),permutation(edges)
            moved=compile_for(roles,edges)
            require(np.array_equal(moved["K"]@t,t@source["K"]),"hidden transition")
            require(np.array_equal(moved["P"]@t,r@source["P"]),"role read")
            for term in ["object","action"]:
                require(np.array_equal(moved[term]@r,t@source[term]),"write map")
            n+=1
    return n


def run():
    g=np.random.default_rng(61405)
    rows=[g.integers(0,17,(length,7)) for length in (1,7,11,32,49)]
    q,counts,_=s.dynamics._pack(rows)
    original=s._trajectory(q,counts,"full",True)
    original=(*original,s.dynamics._pool(original[0],counts))
    tests=32
    delta=np.zeros(len(original))
    no_transfer=[]
    ident=np.arange(7)
    for _ in range(tests):
        r,t=g.permutation(ident),g.permutation(ident)
        moved=run_graph(q[:,r],counts,compile_for(r,t))
        for j,(base,got) in enumerate(zip(original,moved)):
            diff=mx(base[:,t if j in (1,2) else r]-got)
            delta[j]=max(delta[j],diff)
        wrong=run_graph(q[:,r],counts,compile_for(ident,ident))[-1]
        no_transfer.append(mx(original[-1][:,r]-wrong))
    require(max(delta)<1e-12 and min(no_transfer)>1e-8,"numeric transport or negative control")
    k,_=s.matrices()
    b,_=s.matrices("equal_self")
    fingerprint=[float(np.trace(a@a)) for a in [k,b]]
    require(fingerprint[0]!=fingerprint[1],"similarity invariant")
    return dict(version=s.VERSION,source={f:digest(s.HERE/f) for f in
                ("semantic.py","WEIGHTS.json","proof.py","transport.py")},tests_each_factor=check_layouts()//2,
                random_joint_layouts=tests,synthetic_lengths=list(map(len,rows)),
                max_abs_error=dict(zip(("tokens","writes","hidden","projected","drive","scores"),delta.tolist())),
                wrong_layout_min_score_error=min(no_transfer),trace_k_squared_full_equal=fingerprint)


if __name__=="__main__":
    publish("TRANSPORT.json",run(),sys.argv[1:]==["--save"])
