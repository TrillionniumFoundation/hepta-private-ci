"""Stronger matched sparse baseline. Matrix-free batched preconditioned CG for the same readout."""
from smallio import *
def solver(X,Y,w,l,tol):
    n,k=X.shape[1],Y.shape[1]
    B=X.T@(Y*w[:,None])
    d=np.asarray(X.multiply(X).T@w).ravel()[:,None]+l
    def mat(V):return X.T@((X@V)*w[:,None])+l*V
    W=np.zeros((n,k));R=B.copy();Z=R/d;P=Z.copy()
    rho=(R*Z).sum(0)
    cutoff=la.norm(B)*tol
    for step in range(1,2001):
        Q=mat(P)
        a=np.divide(rho,(P*Q).sum(0),out=np.zeros(k),where=rho>0)
        W+=P*a;R-=Q*a
        if la.norm(R)<=cutoff:
            resid=la.norm(B-mat(W))/la.norm(B)
            if resid<=tol:return W,step,float(resid)
            R=B-mat(W);Z=R/d;rho=(R*Z).sum(0);P=Z.copy();continue
        Z=R/d;new=(R*Z).sum(0)
        P=Z+P*np.divide(new,rho,out=np.zeros(k),where=rho>0);rho=new
    raise ArithmeticError('no convergence')
def run():
    test,_=dataset('test')
    rng=np.random.default_rng(4379)
    full={}
    for dm,d in test.items():
        X,Y,w=d.batch(d.train());_,U,score=d.judge('test')
        l=json.loads((D/'dev.json').read_text())['selection'][dm]['gs']
        W=direct(*mass(X,Y,w),l)
        base=(U@W).argmax(1)
        entries=[]
        for rep in range(5):
            row={};order=rng.permutation(['direct','pcg_1e-3','pcg_1e-7'])
            for t in order:
                start=perf_counter()
                if t=='direct':
                    F=direct(*mass(X,Y,w),l);it=1;err=None
                else:F,it,err=solver(X,Y,w,l,float(t[4:]))
                pred=(U@F).argmax(1);duration=perf_counter()-start
                row[str(t)]=dict(seconds=duration,iterations=it,relative_residual=err,score=score(pred)['score'],different=int(sum(pred!=base)))
            entries.append(row)
        rel={m:np.median([v[m]['seconds']/v['direct']['seconds']for v in entries]) for m in row}
        full[dm]=dict(paired_median_ratio_to_direct=rel,times=entries)
        print(dm,rel,entries[0],flush=True)
    (D/'krylov.json').write_text(json.dumps(full,sort_keys=True,indent=1)+'\n')
if __name__=='__main__':run()
