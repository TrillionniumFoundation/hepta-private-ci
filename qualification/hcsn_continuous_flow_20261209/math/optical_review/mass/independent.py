"""R12 independent signed QR, signed logistic likelihood and two-score mass updates."""
import os,sys,json
from pathlib import Path
if __name__=='__main__': os.sched_setaffinity(0,{2})
for lib in ('OPENBLAS','MKL','OMP','BLIS'): os.environ[lib+'_NUM_THREADS']='1'
import numpy as np
from sklearn.datasets import load_digits
from threadpoolctl import threadpool_info
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'support'))
from replay import fit,match,base,STUDY,gate,step,top,ties,hashfile
MODES=['half_mass','winner','all']
def log2cosh(x):
    return np.abs(x)+np.log1p(np.exp(-2*np.abs(x)))
def CE(V,y):
    return np.logaddexp.reduce(V,axis=1)-V[np.arange(len(y)),y]
def proba(V):
    z=np.exp(V-V.max(axis=1,keepdims=True))
    return z/z.sum(axis=1,keepdims=True)
def gates(V,pair):
    i,j=pair
    half=(V[:,i]+V[:,j])/2+log2cosh((V[:,i]-V[:,j])/2)-np.log(2.)
    complement=np.delete(V,pair,axis=1)
    strict=step(20*(half[:,None]-complement)).prod(axis=1)
    weak=gate(V,pair)
    assert np.all((strict>0)==(half>complement.max(axis=1)))
    assert np.all((strict<=weak+1e-12))
    return [strict,weak,np.ones_like(weak)]
def binary(margin):
    return np.logaddexp(0.,-margin)
def optimize(D,update,sign):
    margin=sign*D
    slope=sign*update
    def grad(t):
        return float(-.5*slope@(1-np.tanh((margin+t*slope)/2)))
    start,mid,end=map(grad,[0.,.5,1.])
    assert start<=mid+1e-11 and mid<=end+1e-11
    if start>=0:t=0.
    elif end<=0:t=1.
    else:
        l,r=0.,1.
        for _ in range(56):
            m=.5*(l+r)
            if grad(m)>0:r=m
            else:l=m
        t=.5*(l+r)
        assert abs(grad(t))<1e-10
    diff=float((binary(margin)-binary(margin+t*slope)).sum())
    assert diff>=-1e-10
    return [t,diff,start,mid,end]
def change(V,pair,new,apply):
    old=V[:,pair]
    logmass=old.mean(axis=1)+log2cosh((old[:,0]-old[:,1])*.5)
    bias=logmass-log2cosh(new*.5)
    fresh=np.stack([bias+.5*new,bias-.5*new],axis=1)
    fresh[~apply]=old[~apply]
    return fresh
def synthetic():
    z=np.zeros(3)
    sign=np.array([1,1,-1])
    d=np.ones(3)*2.
    a=optimize(z,d,-sign)[0]
    b=optimize(z,d,sign)[0]
    c=optimize(z,d,np.ones(3))[0]
    assert a==0 and c==1 and abs(b-.5*np.log(2))<1e-14
    # First case can give a third class the win, second can take it away.
    V=np.full((2,10),-4.)
    V[:,:3]=np.array([[.1,-1.,0.],[-.1,-.1,0.]])
    p=[0,1]
    choices=[]
    for g in gates(V,p):
        D=V[:,0]-V[:,1]
        new=D+g*(np.array([0.,5.])-D)
        U=V.copy()
        U[:,p]=change(V,p,new,g>0)
        choices.append(top(U).tolist())
        assert base.peak(proba(U)[:,2:]-proba(V)[:,2:])<1e-13
    assert choices==[[0,2],[2,2],[2,0]]
    return dict(fraction_examples=[a,b,c],initial=top(V).tolist(),final=choices)

def solve_pair(X,Y,old,stream,held,seed,table,P,arm,V,pair):
    # Only labels from the training complement are used in this function.
    i,j=pair
    training=np.r_[old[np.isin(Y[old],pair)],stream[np.isin(Y[stream],pair)]]
    rows=np.r_[training,held,np.setdiff1d(np.r_[old,stream],training)]
    assert np.array_equal(np.sort(rows),np.arange(len(Y)))
    proto=P.copy()
    updated=base.centers(X[training],Y[training],seed,pair,False)
    proto[np.r_[5*i:5*i+5,5*j:5*j+5]]=updated
    Q=base.design(X[rows],proto,table,False)[arm]
    n=len(training)
    sign=np.where(Y[training]==i,1.,-1.)
    binary_score=fit(Q[:n],sign[:,None])(Q)[:,0]
    S=V[rows]
    D=S[:,i]-S[:,j]
    proposals=[]
    for mask in gates(S,pair):
        d=(2*binary_score-D)*mask
        stats=optimize(D[:n],d[:n],sign)
        t=stats[0]
        now=D+t*d
        applied=t*mask>0
        fresh=change(S,pair,now,applied)
        sl=slice(n,n+len(held))
        proposals.append((fresh[sl],now[sl],stats,applied[sl],fresh[np.argsort(rows)]))
    return proposals

def evaluate(V,y,pairs,fits):
    original=top(V)
    routing=np.argsort(sum(pairs,[]))//2
    assert not ties(V)
    sequence=np.empty((3,5,len(y)),'u1')
    data=np.empty((5,3,11))
    endpoints=[]
    diagnostics=[]
    for k,mode in enumerate(MODES):
        current=V.copy()
        decrease=np.zeros(len(y))
        check=dict(positive_support=0,top_changes=0,outside_pred_changes=0,ties=0,
                   max_outside_nll_error=0.,max_pair_mass_error=0.,max_held_identity_error=0.,
                   reverse_error=0.,final_route_changes=0,held_loss_up=0)
        for index,pair in enumerate(pairs):
            i,j=pair
            out=(y!=i)&(y!=j)
            other=np.setdiff1d(np.arange(10),pair)
            fresh,new,stats,applied,_=fits[tuple(pair)][k]
            before=top(current)
            prior=proba(current)
            prev_ce=CE(current,y)
            old_pair_mass=prior[:,pair].sum(axis=1)
            current[:,pair]=fresh
            after=top(current)
            posterior=proba(current)
            delta=CE(current,y)-prev_ce
            sequence[k,index]=after
            D=V[:,i]-V[:,j]
            sign=np.where(y==i,1.,-1.)
            predicted=binary(sign*new)-binary(sign*D)
            predicted[out]=0.
            decrease-=predicted
            assert base.peak(delta-predicted)<1e-12
            err=base.peak((posterior-prior)[:,other])
            check['max_pair_mass_error']=max(check['max_pair_mass_error'],base.peak(posterior[:,pair].sum(1)-old_pair_mass))
            check['max_outside_nll_error']=max(check['max_outside_nll_error'],base.peak(delta[out]))
            check['positive_support']+=int(sum(applied))
            check['top_changes']+=int(sum(before!=after))
            check['outside_pred_changes']+=int(sum(out&(before!=after)))
            check['ties']+=ties(current)
            lost=(before==y)&(after!=y)
            gained=(before!=y)&(after==y)
            move=np.isin(before,pair)!=np.isin(after,pair)
            if k<2: assert not np.any(out&lost)
            if k==0: assert not np.any(move) and np.array_equal(routing[original],routing[after])
            data[index,k]=stats+[err,lost.sum(),gained.sum(),sum(lost&out),sum(gained&out),move.sum()]
        check['final_route_changes']=int(sum(routing[original]!=routing[top(current)]))
        check['max_held_identity_error']=base.peak(CE(V,y)-CE(current,y)-decrease)
        check['held_loss_up']=int(sum(decrease< -1.e-12))
        reverse=V.copy()
        for pair in reversed(pairs):
            reverse[:,pair]=fits[tuple(pair)][k][0]
        check['reverse_error']=base.peak(reverse-current)
        assert max(v for name,v in check.items() if name.endswith('_error'))<1e-12
        endpoints.append([int(sum(top(current)==y)),float(CE(current,y).sum())])
        diagnostics.append(check)
    return endpoints,data.tolist(),sequence,diagnostics

def joint_training(V,Y,source,stream,pairs,fits,diag):
    rows=np.r_[source,stream]
    initial=CE(V[rows],Y[rows])
    for k in range(3):
        final=V[rows].copy()
        expected=0.
        for p in pairs:
            q=fits[tuple(p)][k]
            expected+=q[2][1]
            final[:,p]=q[-1][rows]
        measured=float(np.sum(initial-CE(final,Y[rows])))
        err=abs(measured-expected)
        assert err<1e-9 and measured>0
        diag[k]['max_joint_train_error']=err

def main():
    assert os.sched_getaffinity(0)=={2} and all(t['num_threads']==1 for t in threadpool_info())
    X,Y=load_digits(return_X_y=True)
    assert base.sha(X.astype('u1').tobytes()+Y.astype('u1').tobytes())==base.INPUT
    X=X/8.-1.
    table,check=base.price()
    old=HERE.parent/'support'
    history=json.loads((old/'CPU.json').read_bytes())
    assert history['predictions_sha']==hashfile(old/'HELD.npz')
    reference=np.load(old/'HELD.npz',allow_pickle=False)
    results=dict(r11_sha=hashfile(old/'CPU.json'),input_sha=base.INPUT,basis_check=check,
                 modes=MODES,tests=synthetic(),records=[],diagnostics=[])
    held={'labels':Y.astype('u1')}
    for seed in base.SEEDS:
        for ids in np.array_split(np.arange(len(X)),5):
            train=np.delete(np.arange(len(X)),ids)
            stream=train[0::5]
            source=np.setdiff1d(train,stream)
            P=base.centers(X[source],Y[source],seed,range(10),False)
            H=base.design(X,P,table,False)
            for k,arm in enumerate(base.ARMS):
                score=fit(H[k,source],2*np.eye(10)[Y[source]]-1.)(H[k])
                v=score[ids]
                tag=f'{seed}_{ids[0]}_{arm}'
                assert np.array_equal(top(v),reference[tag+'_initial'])
                groups=[[[i,i+1] for i in range(0,10,2)],match(score[source],Y[source])[0]]
                proposals={}
                kept=[]
                for scheme,pairs in enumerate(groups):
                    assert history['folds'][len(results['records'])//2][5+scheme][0]==pairs
                    for pair in pairs:
                        if tuple(pair) not in proposals:
                            proposals[tuple(pair)]=solve_pair(X,Y,source,stream,ids,seed,table,P,k,score,pair)
                    head,rows,seq,diag=evaluate(v,Y[ids],pairs,proposals)
                    joint_training(score,Y,source,stream,pairs,proposals,diag)
                    results['records'].append([int(ids[0]),seed,arm,scheme,pairs,int(sum(top(v)==Y[ids])),
                                               float(CE(v,Y[ids]).sum()),head,rows])
                    kept.append(seq)
                    results['diagnostics'].append(diag)
                held[tag]=np.stack(kept)
            print(seed,int(ids[0]),flush=True)
    assert len(results['records'])==90
    file=HERE/'HELD.npz'
    np.savez_compressed(file,**held)
    results['held_sha']=hashfile(file)
    (HERE/'CPU.json').write_text(json.dumps(results,separators=(',',':'),allow_nan=False)+'\n')
if __name__=='__main__': main()

