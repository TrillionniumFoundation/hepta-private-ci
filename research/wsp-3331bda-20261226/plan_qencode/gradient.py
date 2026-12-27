"""Additional same-system gradient controls at frozen graph witnesses."""
from pareto import *
from scipy.optimize import minimize


def scaled(A,b):
    x=np.zeros(A.shape[1])
    calls=0
    logs=[]
    for rho in (2**-8,2**-16,2**-24,na.RIDGE):
        n=0
        best=float('inf')
        def f(z):
            nonlocal n,x,best
            if n>=na.MAX//4:
                raise TimeoutError
            n+=1
            v=np.minimum(A@z-b,0.)
            loss=float((v@v/rho+z@z)/2)
            if loss<best:
                x=z.copy()
                best=loss
            return loss,A.T@v/rho+z
        try:
            r=minimize(f,x,jac=True,method='L-BFGS-B',options=dict(maxls=48,maxcor=32,maxiter=na.MAX//4,
                    maxfun=na.MAX//4,gtol=1e-12,ftol=2**-52))
            status=int(r.status)
        except TimeoutError:
            status='budget'
        calls+=n
        logs.append([status,n,best])
    require(calls<=na.MAX,'gradient budget')
    return x,dict(stages=logs,calls=calls,norm=float(np.linalg.norm(x)),
                  surrogate_gap=float(np.min(A@x-b)))


def inspect_one(t,row,mode):
    use=list(range(t.n))
    for j in row['protected']:
        use.extend(t.spans[j])
    active=row['active']
    a=t.A[use][:,active]
    b=t.b[use]+float(PAD)
    lengths=np.linalg.norm(a,axis=1)
    live=lengths>0
    require(not np.any((~live)&(b>0)),'zero row')
    A=a[live]/lengths[live,None]
    B=b[live]/lengths[live]
    try:
        q,info=scaled(A,B) if mode=='scaled' else na.solve(A,B,mode)
    except (RuntimeError,np.linalg.LinAlgError) as ex:
        return dict(solver_error=str(ex))
    cap=float(CAP)*(1-2**-33)
    factor=min(1,cap/max(np.linalg.norm(q),1.e-30))
    d=np.zeros(151)
    d[active]=q*factor
    actor,receipt=load(d)
    if mode=='direct':
        require(receipt['archive']==row['arms']['direct']['archive'],'same direct solution')
    states,actions,labels=na.check(t.p,t.tree)
    actions.update({k:4+int(v) for k,v in labels.items()})
    gap=F(100)
    for k,a0 in actions.items():
        s=states[k]
        pred=actor.predict(t.p,s)
        protected(BASE.predict(t.p,s),pred)
        scores=vector(pred['q'])
        gap=min(gap,min(scores[a0]-scores[j] for j,m in enumerate(CTX.legal(t.p,s)) if m and j!=a0))
    changed=[]
    for key,s in t.states.items():
        pred=actor.predict(t.p,s)
        old=BASE.predict(t.p,s)
        protected(old,pred)
        if sc.action(t.p,s,pred)!=sc.action(t.p,s,old):
            changed.append(key)
    complete=na.present(t.p,actor)==t.tree
    same=sha(pack(sorted(changed)))==row['changed']
    return dict(archive=receipt['archive'],words=receipt['words'],norm=sqrt(float(F(receipt['cost']))),
            live=int(sum(live)),solver=info,scale=float(factor),matched_tree=complete,exact_min=str(gap),
            min_gap=float(gap),observed_changes=len(changed),same_changed_set=same,
            tree_pass=complete and gap>=GAP,all_pass=complete and gap>=GAP and same)


def controls():
    worlds,paths=routes()
    indiv=json.loads((HERE/'collateral.json').read_bytes())['worlds']
    sparse=json.loads((HERE/'pareto.json').read_bytes())['rows']
    out={}
    for i in TARGET:
        k=str(i)
        t=Task(worlds[i],paths[i],indiv[k]['rows'])
        rows={}
        for mode in ('direct','bp','gradient','scaled'):
            rec=inspect_one(t,sparse[k],mode)
            rows[mode]=rec
            print(i,mode,rec.get('all_pass'),rec.get('min_gap'),rec.get('observed_changes'),
                  rec.get('norm'),rec.get('solver',{}).get('calls'),flush=True)
        out[k]=rows
    return dict(rows=out,sources={k:sha((HERE/k).read_bytes()) for k in ('gradient.py','pareto.json','GRADIENT.md')})


if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('--check',action='store_true')
    arg=ap.parse_args()
    dest=HERE/'gradient.json'
    raw=pack(controls())+b'\n'
    if arg.check:
        require(raw==dest.read_bytes(),'replay')
    else:
        with dest.open('xb') as f:
            f.write(raw)
    print(len(raw),sha(raw))
