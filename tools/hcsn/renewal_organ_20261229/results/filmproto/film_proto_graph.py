"""Graph-aware rescue of impossible empty predictions.
Only lawful if the task requires a nonempty result and the graph is frozen."""
from pathlib import Path
from functools import lru_cache
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from film_proto_input import np,INF,check,respond,decide,reduce


def graph_table(g,ids,roles):
    """One cached Boolean per entity and program. It does not receive correct outputs."""
    words=sorted(set(roles))
    memo={}
    def possible(x,p):
        # Existence only: at a depth <=3, drop every revisit of the source.
        if p[0] not in g[x]:return False
        def step(u,n):
            return any(v!=x and (n+1==len(p) or step(v,n+1))
                       for v in g[u].get(p[n],()))
        return step(x,0)
    for x in set(ids.ravel()):
        for p in words:
            memo[int(x),str(p)]=possible(int(x),str(p))
    return memo


def apply_filter(cand,ctx,domains,roles,memo):
    """Align a second forward pass restricting exactly the empty endpoints."""
    ids=cand['ids'];rows=sorted(set(roles))
    cols=np.array([rows.index(p) for p in roles])
    pos=np.array([[memo[x,p] for p in rows] for x in ids.ravel()]).reshape(
         *ids.shape,len(rows))[:,:,cols]
    # Reuse first-hop reducer with a local extension; invalid cells need
    # explicit INF masks, not finite penalties.
    C=cand['score']+np.float32(1)/np.sqrt(cand['lengths'])
    F=C[:,:,None]+np.float32(.5)*ctx
    R=np.where(pos,F,np.float32(1e4))
    u=R.argmin(axis=1)
    q=np.arange(len(C))[:,None];j=np.arange(len(roles))[None,:]
    A=np.rint(R[q,u,j].astype('f8')*(1<<32)).astype('i8')
    A[A==int(1e4*(1<<32))]=INF
    entities=ids[q,u]
    seq=np.lexsort((np.broadcast_to(j,A.shape),ctx[q,u,j],u,A),axis=1)
    rank=np.empty_like(seq);rank[q,seq]=j
    return A,rank,entities


def decide_arms(pack,roles,rows,cols,bias=None,permit=None):
    A,rank,entities=pack
    ix=np.ix_(rows,cols)
    x=A[ix]
    if permit is not None:x=np.where(permit,x,INF)
    active=x.min(axis=1)<INF
    p=cols[decide(np.where(active[:,None],x,0),rank[ix],bias)]
    return p,entities[rows,p],active


def build_exceptions(pack,roles,rows,cols,memo,bias=None,permit=None):
    p,x,valid=decide_arms(pack,roles,rows,cols,bias,permit)
    check(np.all(valid),'protected coverage')
    return {(int(i),str(w)) for i,w in zip(x,roles[p]) if not memo[i,w]}


def crossover(before,alternative,memo,roles,keep):
    p,x,valid=before;q,y,nonempty=alternative
    check(np.all(valid),'base eligibility')
    swap=np.array([not memo[i,w] and (i,w) not in keep
         for i,w in zip(x,roles[p])])&nonempty
    return (np.where(swap,q,p),np.where(swap,y,x),valid)
