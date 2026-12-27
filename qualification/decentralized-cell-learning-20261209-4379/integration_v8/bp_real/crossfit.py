"""Compare in-sample and profile-excluded supervision for upper-layer weights."""
from trained import *
def constrained(S,Y,w):
    # One scalar per expert, shared by all action classes. Exhaust all nonempty faces of a simplex.
    k=Y.shape[1];D=np.stack([S[:,j*k:(j+1)*k]for j in range(4)],axis=-1).reshape(-1,4)
    G=D.T@(np.repeat(w,k)[:,None]*D)
    h=D.T@(np.repeat(w,k)*Y.ravel())
    def cost(q):return float(q@G@q-2*q@h)
    best=np.eye(4)[0]
    for mask in range(1,16):
        ind=[j for j in range(4)if mask>>j&1]
        a=np.ones((len(ind)+1,len(ind)+1));a[-1,-1]=0.;a[:-1,:-1]=G[np.ix_(ind,ind)]
        s=la.solve(a,np.r_[h[ind],1.])[:-1]
        q=np.zeros(4);q[ind]=s
        if q.min()>=0 and cost(q)<cost(best):best=q
    assert best.min()>=0 and abs(best.sum()-1)<1.e-12
    return np.vstack([q*np.eye(k)for q in best]),best
def prepare(d):
    train=d.train();X,Y,w=d.batch(train);k=Y.shape[1]
    start=perf_counter()
    G,H=mass(X,Y,w)
    def maps(G,H):return np.hstack([4*direct(G,H,r) for r in RIDGES[1:]])
    A=maps(G,H);U=np.tanh(X@A)
    taught=perf_counter()-start
    pre=perf_counter();V=np.empty_like(U);n=0;err=0.
    ids=np.array([d.keys[i][0]for i in train])
    for p in d.full:
        j=np.where(p==ids)[0]
        g,h=mass(X[j],Y[j],w[j]);B=maps(G-g,H-h)
        V[j]=np.tanh(X[j]@B);n+=len(j)
        if p in (d.full[0],d.full[-1]):
            keep=np.where(p!=ids)[0]
            L=maps(*mass(X[keep],Y[keep],w[keep]))
            err=max(err,float(abs(B-L).max()))
    assert n==len(X.indptr)-1 and err<1.e-7
    audit=dict(analytic_seconds=taught,exclusion_seconds=perf_counter()-pre,cold_spotcheck_max_abs=err,
        rows=n,excluded_groups=len(d.full))
    _,Z,score=d.judge('dev')
    hyps={};scores={}
    for j,r in enumerate(RIDGES[1:]):
        hyps['pick/'+str(r)]=np.vstack([np.eye(k)*float(i==j)for i in range(4)])
    for name,F in [('fit',U),('loo',V)]:
        scale=perf_counter()
        g=F.T@(F*w[:,None]);h=F.T@(Y*w[:,None])
        for reg in RIDGES:hyps[name+'/'+str(reg)]=direct(g,h,reg)
        hyps['simplex_'+name],q=constrained(F,Y,w)
        audit[name+'_weights']=q.tolist()
        audit[name+'_decode_seconds']=perf_counter()-scale
        audit[name+'_projection_scores']=[float(w@((F[:,k*j:k*(j+1)].argmax(1)==Y.argmax(1))*1.)/w.sum())for j in range(4)]
    dev=np.tanh(Z@A)
    for name,B in hyps.items():
        scores[name]=score((dev@B).argmax(1))['score']
    sel={g:max((t for t in scores if t.startswith(g+'/')),key=scores.get) for g in ['pick','fit','loo']}
    sel.update(simplex_fit='simplex_fit',simplex_loo='simplex_loo')
    audit.update(selection=sel,dev=scores)
    print(d.dm,sel,audit['exclusion_seconds'],flush=True)
    return A,{k:hyps[m]for k,m in sel.items()},audit
def run():
    data,_=dataset('dev')
    models={};audit={}
    for name,d in data.items():
        A,dec,audit[name]=prepare(d);models[name]=A,dec
    (ROOT/'cross_dev.json').write_text(json.dumps(audit,sort_keys=True,indent=1)+'\n')
    del data
    test,_=dataset('test')
    groups=defaultdict(dict);check={};frozen=json.loads((D/'transfer.json').read_text())
    for name,d in test.items():
        _,X,score=d.judge('test');A,dec=models[name]
        for label,B in dec.items():
            scores=score(outputs(A,B,X))
            groups[label].update(scores['by'])
        for label in ['gs','logistic']:groups[label].update(frozen['domains'][name]['metrics'][label]['by'])
        reg=json.loads((D/'dev.json').read_text())['selection'][name]['gs']
        j=RIDGES[1:].index(reg);k=len(d.acts)
        proj=np.tanh(X@A)[:,j*k:(j+1)*k]
        p=(X@A[:,j*k:(j+1)*k]).argmax(1)
        assert score(p)['score']==frozen['domains'][name]['metrics']['gs']['score']
        check[name]=dict(ridge=reg,rows=len(p),argmax_changed=int(sum(p!=proj.argmax(1))))
    combined={k:float(np.mean(list(m.values())))for k,m in groups.items()}
    assert abs(combined['fit']-json.loads((ROOT/'result.json').read_text())['means']['analytic'])<1.e-9
    out=dict(verification=check,combined=combined,vs_gs={k:paired(g,groups['gs'])for k,g in groups.items()},
             selection_sha=sha((ROOT/'cross_dev.json').read_bytes()),plan_sha=sha((ROOT/'fix_plan.json').read_bytes()))
    (ROOT/'cross.json').write_text(json.dumps(out,sort_keys=True,indent=1)+'\n')
    print(combined,check)
if __name__=='__main__':
    with threadpool_limits(limits=1):run()
