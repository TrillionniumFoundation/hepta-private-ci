"""Direct, iterative and approximate updates at the same model checkpoints."""
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent/'telecom'))
from online import *
import scipy.sparse as sp
from time import perf_counter_ns
from statistics import median
def save(k,x):(ROOT/(k+'.json')).write_text(json.dumps(x,indent=1,sort_keys=True,allow_nan=False)+'\n')
def run_data():
    rows,a=data();assert a==read('audit')
    X=design(rows)
    I=np.array([i for i,r in enumerate(rows)if r[0]=='train'and r[2][1]in KNOWN])
    J=np.array([i for i,r in enumerate(rows)if r[0]=='test'])
    acts=sorted({rows[i][5]for i in I})
    G,H=mass(X[I],np.eye(len(acts))[[acts.index(rows[i][5])for i in I]],weights(rows,I))
    W=direct(G,H,.3)
    events,by=stream(rows);width=[len(acts)];E=[];id0=[];sw=[]
    for _,kind,e in events:
        if kind==0:continue
        z=by[e]
        for i in z:
            a=rows[i][5]
            if a not in acts:acts.append(a)
            id0.append(acts.index(a))
        sw.extend([25/len(z)]*len(z))
        E+=z;width.append(len(acts))
    Y=np.eye(len(acts))[id0]
    return rows,X,J,W,acts,np.array(E),np.array(sw),Y,width,[len(by[e])for _,kind,e in events if kind==1]
def batches(d,b):
    rows,X,J,W,acts,E,sw,Y,width,lengths=d
    n=0;arr=[];start=0;A=X[E];A.sort_indices()
    for t,l in enumerate(lengths,1):
        n+=l
        if t%b==0 or t==len(lengths):
            k=width[t]
            assert np.all(Y[:n,k:]==0)
            arr.append((t,A[start:n],Y[start:n,:k],sw[start:n],A[:n],Y[:n,:k],sw[:n]))
            start=n
    return arr
def solve(G,B,U):
    # Parallel independent scalar CG recurrences in a matrix (no inter-RHS mixing).
    P=np.diag(G)[:,None]
    R=B-G@U;D=R/P
    r2=lambda A,B:np.einsum('ij,ij->j',A,B)
    stop=(1.e-10*np.maximum(1,np.linalg.norm(B,axis=0)))**2
    active=r2(R,R)>stop;rho=r2(R,D)
    for step in range(128):
        if not active.any():return U,step
        D[:,~active]=0;Z=G@D
        alpha=np.divide(rho,r2(D,Z),where=active,out=np.zeros_like(rho))
        U+=D*alpha;R-=Z*alpha
        active&=r2(R,R)>stop
        V=R/P;cur=r2(R,V)
        D=V+D*np.divide(cur,rho,where=active,out=np.zeros_like(rho));rho=cur
    return U,128
def repeat(d,B,name,cold=None):
    rows,X,J,W0,acts,E,sw,YY,width,lens=d
    t=perf_counter_ns();W=W0.copy();lam=30.
    if name=='wood':P=np.eye(W.shape[0])/lam
    if name in ('cold','pcg'):G=lam*np.eye(W.shape[0]);H=lam*W0
    init=perf_counter_ns()-t
    costs=[];nits=[];diff=[];deltas=[];preds=[];resid=[]
    for j,(i,A,Y,w,Z,T,Wt)in enumerate(B):
        t=perf_counter_ns();k=Y.shape[1];W=pad(W,k)
        if name=='wood':
            U=A@P;C=A@U.T;C.flat[::len(C)+1]+=1/w
            L=la.cholesky(C,lower=True,check_finite=False)
            V=la.solve_triangular(L,U,lower=True,check_finite=False)
            W+=V.T@la.solve_triangular(L,Y-A@W,lower=True,check_finite=False)
            P-=V.T@V
        if name in ('cold','pcg'):
            F,Q=mass(A,Y,w)
            G+=F;H=pad(H,k)+Q
            if name=='cold':W=la.solve(G,H,assume_a='pos',check_finite=False)
            else:
                W,nstep=solve(G,H,W);nits.append(nstep)
        if name in ('sgd','nlms'):
            # Mini-batch SGD on each new block, or normalized per-example LMS; no assumed equivalence to the full objective.
            if name=='sgd':
                bound=w@np.array(A.multiply(A).sum(1)).ravel()
                W-=A.T@(w[:,None]*(A@W-Y))/bound
            else:
                for r in range(A.shape[0]):
                    sl=slice(A.indptr[r],A.indptr[r+1]);u=A.indices[sl];x=A.data[sl]
                    W[u]+=np.outer(x,Y[r]-x@W[u])/(x@x+1)
        if name=='full':
            # One full retained-data gradient step using its exact quadratic line search.
            R=Z@W-T
            grad=Z.T@(Wt[:,None]*R)+lam*(W-pad(W0,k))
            g2=(grad**2).sum();Ag=Z@grad
            if g2>0:W-=grad*(g2/(Wt@(Ag*Ag).sum(1)+lam*g2))
        costs.append((perf_counter_ns()-t)/1.e9)
        if name=='pcg':resid.append(float(np.max(np.linalg.norm(G@W-H,axis=0)/np.maximum(1.,np.linalg.norm(H,axis=0)))))
        if cold is None:preds.append(W.copy())
        elif j==len(B)-1 or i in (32,64,128,256):
            ref=cold[j];diff.append(int(((X[J]@W).argmax(1)!=(X[J]@ref).argmax(1)).sum()))
            deltas.append(float(np.max(abs(W-ref))))
        if not np.isfinite(W).all():raise ValueError(name)
    score={}
    for label,src in [('known',KNOWN),('mini',['m']),('workflow',['fw','ow'])]:
        ids=[i for i in J if rows[i][2][1]in src]
        x=metric(rows,ids,acts,predict(W,X[ids],acts))
        score[label]={a:x[a]for a in ('balanced','complete','bundle_match','tool_top')}
    return preds,dict(nupdates=len(B),init=init/1.e9,total=init/1.e9+sum(costs),p50=median(costs),p95=np.quantile(costs,.95),
            iterations=sum(nits),capped=nits.count(128),relative_residual=max(resid,default=0.),
            differences=diff,max_parameter_diff=max(deltas,default=0.),score=score)
def run():
    d=run_data()
    methods=['cold','wood','pcg','sgd','nlms','full']
    results={}
    for b in (1,8,32):
        B=batches(d,b)
        gold,warm=repeat(d,B,'cold')
        assert abs(warm['score']['mini']['balanced']-read('online')['snapshots']['300']['models']['anchor30']['mini']['balanced'])<1.e-11
        assert len(B)==math.ceil(300/b)
        results[str(b)]={k:[]for k in methods}
        for k in methods[1:]:repeat(d,B[:2],k,gold)
        for r in range(3):
            for k in methods[r*2:]+methods[:r*2]:
                _,v=repeat(d,B,k,gold)
                if k in ('cold','wood'):assert not any(v['differences'])
                results[str(b)][k].append(v)
                if r==0:print(b,k,v['total'],v['score']['mini']['balanced'],v['max_parameter_diff'],v['capped'],flush=True)
        del gold
        save('results',dict(plan=sha((ROOT/'plan.json').read_bytes()),measurements=results))
if __name__=='__main__':run()
