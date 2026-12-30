"""Common separating boundary and independent choice of each previous old mistake."""
import sys
from pathlib import Path
SLOT_BASE=Path(__file__).resolve().parent
SRC=SLOT_BASE.parent/'frontier'
if not (SRC/'replay.py').exists(): SRC=SLOT_BASE.parent/'cand_frontier20'
sys.path.insert(0,str(SRC.resolve()))
from replay import *

def slot_inputs(work,archive,index):
    H,d=aligned(work)
    truth=d['truth'].astype('i8')
    forced=d['forced'].astype('i8')
    ix,j=np.nonzero(truth!=forced)
    assert len(ix)==19 and set(d['split'][ix])=={0} and len(set(ix))==10
    a,b=truth[ix,j],forced[ix,j]
    x=np.column_stack([H[ix,j],np.ones(len(ix))])
    C=np.eye(7)[a]-np.eye(7)[b]
    M=(C[:,:,None]*x[:,None,:]).reshape(len(ix),903)
    assert np.linalg.matrix_rank(M)==len(ix)
    L=np.linalg.pinv(M)
    assert np.max(np.abs(M@L-np.eye(len(ix))))<1.e-10
    skip=np.full(truth.shape,-1,dtype='i8')
    skip[ix,j]=b
    p,t,*_=inputs(archive,index)
    proof=json.loads((SRC/'separation.json').read_text())
    m,_=installed(t,p,proof)
    for name in ['wide','refined']:
        m[name]=replay(json.loads((SRC/(name+'.json')).read_text())['patch'],t)
    return H,truth,forced,skip,(ix,j,a,b),M,L,p,t,m

def null(X,M,L):
    return (X.ravel()-L@(M@X.ravel())).reshape(X.shape)

def scan(H,t,skip,W,g=.05):
    n,slots=t.shape
    worst=np.inf
    pairs=[]
    total=0
    for i in range(0,n,512):
        y=t[i:i+512].ravel()
        s=score(H[i:i+512].reshape(-1,128),W)
        target=s[np.arange(len(y)),y]
        s[np.arange(len(y)),y]=-np.inf
        skip_here=skip[i:i+512].ravel()
        ids=np.nonzero(skip_here>=0)[0]
        if len(ids):s[ids,skip_here[ids]]=-np.inf
        excess=s-target[:,None]
        worst=min(worst,-float(excess.max()))
        rows,cols=np.nonzero(excess>-g)
        total+=len(rows)
        kk=np.argsort(-excess[rows,cols],kind="stable")[:512]
        pairs.extend((float(excess[j,k]),int(j+i*slots),int(k)) for j,k in zip(rows[kk],cols[kk]))
    pairs.sort(reverse=True)
    return dict(violated=total,min_margin=worst),[(r,c) for _,r,c in pairs[:2048]]

def whiten(H,M):
    X=np.column_stack([H.reshape(-1,128)[::17],np.ones((H.shape[0]*48+16)//17)])
    P=np.linalg.cholesky(X.T@X/len(X)+1.e-5*np.eye(129))
    D=np.linalg.inv(P)
    F=(M.reshape(-1,129)@D.T).reshape(M.shape)
    U=np.linalg.pinv(F)
    Q=(U.T.reshape(-1,129)@D).reshape(U.T.shape).T
    assert np.max(np.abs(M@Q-np.eye(len(M)))) <1.e-10
    return P,D,F,U,Q

def aligned(work):
    local=json.loads((work/'ready.json').read_text())
    ref=json.loads((SRC/'states.json').read_text())
    for r in local,ref:r.pop('cpu_seconds')
    assert local==ref
    H,d=cached(work)
    assert canonical(d)==ref['labels_sha']
    return H,d
