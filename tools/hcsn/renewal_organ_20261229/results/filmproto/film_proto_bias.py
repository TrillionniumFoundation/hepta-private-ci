"""Pointwise greatest safe local shifts and nearest-neighbor exposure.
Scores use exact Q32 units of a frozen float32 first stage."""
from pathlib import Path
import sys,json,itertools
sys.path.insert(0,str(Path(__file__).resolve().parent))
from film_proto_input import np,check,Q,INF,decide


def protect(screens,desired):
    """Greatest integer shifts <= requested vector preserving all old winners.
    Each pair A,rank is a matrix whose columns are the SAME prototype IDs.
    Using A=INF masks a prototype only on that row.
    """
    u=np.asarray(desired,dtype='i8')
    check(np.max(np.abs(u))<INF//16,'shift bound')
    mats=[];anchors=[]
    for A,rank in screens:
        anchor=decide(A,rank)
        margin=A-A.min(axis=1,keepdims=True)
        mats.append(np.where(A<INF,margin,INF))
        anchors.append(anchor)
    M=np.concatenate(mats,axis=0);at=np.concatenate(anchors)
    check(M.shape[1]==len(u),'shape')
    b=u.copy()
    # Multi-source Dijkstra with nonnegative edges. A screen row is an
    # outgoing star from its incumbent. Visit each star exactly once.
    done=np.zeros(len(u),bool)
    sources={}
    for j,x in enumerate(at):sources.setdefault(int(x),[]).append(j)
    for _ in range(len(u)):
        w=int(np.where(done,INF,b).argmin())
        if w not in sources:
            done[w]=True
            continue
        done[w]=True
        for t in sources[w]:b=np.minimum(b,b[w]+M[t])
    check(np.all(b<=u) and np.all(b[None,:]-b[at,None]<=M),'closure')
    for A,rank in screens:check(np.array_equal(decide(A,rank),decide(A,rank,b)),'retention')
    return b


def training(A,rank,sub,tmp,roles,entity):
    """Inputs must contain only fitting records and their own prototype columns."""
    n=len(A)
    check(A.shape==(n,n),'fit only')
    cross=(tmp[:,None]!=tmp[None,:])&(sub[:,None]!=sub[None,:])
    B=np.where(cross,A,INF)
    current=decide(B,rank)
    eligible=B<INF
    good=(entity==sub[:,None])&(roles[:,None]==roles[None,:])
    hit=good[np.arange(n),current]
    gap=B-B.min(axis=1,keepdims=True)
    cap=Q//8
    # Average among the nearest eight cross-template margins at this address.
    k=min(8,n)
    R=np.partition(np.minimum(gap,cap),k-1,axis=0)[:k].sum(axis=0)//k
    # Average among the nearest same-head licensed contexts of this route.
    local=np.array([[s[0]==t[0] for t in roles] for s in roles])
    din=np.where(eligible&local,gap,cap)
    D=np.partition(np.minimum(din,cap),k-1,axis=0)[:k].sum(axis=0)//k
    gain=good.astype('i8')-hit[:,None]
    order=np.argsort(gap,axis=0,kind='stable')
    ordered=np.take_along_axis(gap,order,axis=0)
    best={}
    for loss in (1,2):
        signed=np.where(gain<0,gain*loss,gain)
        u=np.take_along_axis(signed,order,axis=0).cumsum(axis=0)
        end=np.vstack((ordered[:-1]<ordered[1:],np.ones((1,n),dtype=bool)))
        val=np.where(end&(ordered<cap),u,0)
        index=val.argmax(axis=0)
        best[loss]=np.where(val.max(axis=0)>0,ordered[index,np.arange(n)]+1,0)
    # One-column suppression. Runner-up changes are evaluated on the
    # current cross-template query, so no self-candidate can serve as runner.
    C=B.copy()
    C[np.arange(n),current]=INF
    runner=decide(C,rank)
    runner_good=good[np.arange(n),runner]
    improve=runner_good.astype(int)-hit.astype(int)
    threshold=C.min(axis=1)-B.min(axis=1)+1
    suppress=np.zeros(n,dtype='i8')
    for j in np.unique(current):
        mask=(current==j)&(threshold<=cap)
        for t in sorted(set(threshold[mask])):
            if int(improve[mask&(threshold<=t)].sum())>0:
                suppress[j]=-t;break
    return dict(density=R//2,typed_density=D//2,step=best[1],cautious=best[2],
                half_step=best[1]//2,suppress=suppress,local=suppress+best[2]//2)


def screens(A,rank,tmp,mode):
    out=[(A,rank)]
    if mode in ('loo','strong'):
        out.append((np.where(np.eye(len(A),dtype=bool),INF,A),rank))
    if mode=='strong':
        out.append((np.where(tmp[:,None]!=tmp[None,:],A,INF),rank))
    return out


def local_insertion(A,rank,old,want):
    """New columns are appended. Integer equality in the final score favors old.
    No update to old columns. Return first admissible floor in cost, i.e.
    the largest allowed bonus for each new prototype separately."""
    prev=np.where(old[None,:],A,INF)
    keeper=decide(prev,rank)
    gap=np.where(A<INF,A-prev.min(axis=1,keepdims=True),INF)
    bound=gap.min(axis=0)
    out=np.where(old,0,np.minimum(want,bound))
    check(np.all((A-out)[...,~old]>=prev.min(axis=1,keepdims=True)),'append')
    return keeper,out


def choose_appended(A,rank,old,bias):
    previous=np.where(old[None,:],A,INF)
    hidden=~old
    changed=np.where(hidden[None,:]&(A<INF),A-bias,INF).min(axis=1)<previous.min(axis=1)
    incumbent=decide(previous,rank)
    proposal=decide(A,rank,bias)
    return np.where(changed,proposal,incumbent)
