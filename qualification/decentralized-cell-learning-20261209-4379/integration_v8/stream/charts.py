"""Rank selected columns of a subscriber residual without fitting on that subscriber's test rows."""
from pathlib import Path
import sys
P0=Path(__file__).resolve().parent
sys.path.insert(0,str(P0.parent/'acceleration'))
from compete import *
from scipy.linalg.blas import dgemm
from itertools import product
def write0(k,x):(P0/(k+'.json')).write_text(json.dumps(x,indent=1,allow_nan=False,sort_keys=True)+'\n')
def prior(d):
    rows,X,J,W0,acts,*_=d
    K=np.array([i for i,r in enumerate(rows)if r[0]=='train' and r[2][1]in KNOWN])
    Y=np.eye(W0.shape[1])[[acts.index(rows[i][5])for i in K]]
    G,H=mass(X[K],Y,weights(rows,K));return G,H
def order(G,H,mode):
    if mode=='energy':v=np.diag(G)[192:]
    elif mode=='random':v=np.random.default_rng(4379).random(576)
    else:
        B=G[:192,192:]
        L=la.cholesky(G[:192,:192]+30*np.eye(192),lower=True)
        T=la.solve_triangular(L,B,lower=True)
        v=np.diag(G)[192:]-(T*T).sum(0)
        assert np.min(v)>-1.e-9
        if mode=='gain':
            U=la.solve_triangular(L,H[:192],lower=True)
            v=((H[192:]-T.T@U)**2).sum(1)/(v+30.)
    return 192+np.argsort(-v,kind='stable')
def pick(seq,k):return np.r_[np.arange(192),sorted(seq[:k])].astype(int)
def update(d,arr,idx,lam,inplace=True,check=False):
    rows,X,J,W0,acts,E,weights0,Ytab,width,lens=d
    n=len(idx);P=np.eye(n)/lam;R=np.zeros((n,W0.shape[1]));shift=0;errors=[]
    forced=(n==len(W0))
    if check:inv0=np.eye(n)
    for i,A,Y,w,Z,T,Wt in arr:
        k=Y.shape[1]
        R=pad(R,k)
        b=A if forced else A[:,idx]
        C=b@P
        V=b@C.T;V.flat[::len(V)+1]+=1/w
        L=la.cholesky(V,lower=True,check_finite=False,overwrite_a=True)
        D=la.solve_triangular(L,C,lower=True,check_finite=False)
        target=Y-A@pad(W0,k)-b@R
        R+=D.T@la.solve_triangular(L,target,lower=True,check_finite=False)
        if inplace:
            S=dgemm(-1.,D,D,trans_a=1,beta=1.,c=P.T,overwrite_c=True)
            if i==1:assert np.shares_memory(S,P)
            P=S.T
        else:P-=D.T@D
        if check and i in (1,4,16,64,128,256,300):
            M=Z[:,idx];F,B=mass(M,T-Z@pad(W0,k),Wt)
            R0=direct(F,B,lam)
            W=pad(W0,k).copy();W[idx]+=R
            Wc=pad(W0,k).copy();Wc[idx]+=R0
            r=dict(i=i,max_abs=float(abs(R0-R).max()),mismatches=int(np.count_nonzero((X[J]@W).argmax(1)!=(X[J]@Wc).argmax(1))),
                   inverse_defect=float(np.linalg.norm(P@(F+lam*inv0)-inv0,np.inf)))
            errors.append(r)
            assert r['mismatches']==0 and r['max_abs']<1.e-9
    W=pad(W0,R.shape[1]).copy();W[idx]+=R
    return W,errors
def run():
    d=run_data();d[3].setflags(write=False);a=batches(d,1)
    t=perf_counter_ns();G,H=prior(d);prep=(perf_counter_ns()-t)/1e9
    stats={};chosen={};orderings={}
    for mode in ['energy','conditional','gain','random']:
        t=perf_counter_ns();seq=order(G,H,mode);dt=(perf_counter_ns()-t)/1e9
        orderings[mode]=seq
        cand=[]
        for k,lam in product([0,32,64,128,192],[10.,30.,100.,300.]):
            idx=pick(seq,k);time=perf_counter_ns();W,_=update(d,a,idx,lam)
            sec=(perf_counter_ns()-time)/1e9;dev=subscore(d,lambda A:A@W,'dev',['m'])
            cand.append(dict(extra=k,lam=lam,fit=sec,metric=dev))
        stats[mode]=dict(candidates=cand,rank_time=dt,order_sha=sha(seq.astype('<i8').tobytes()))
        e=max(cand,key=lambda e:e['metric']['balanced'])
        chosen[mode]=dict(extra=e['extra'],lam=e['lam'])
        print(mode,chosen[mode],e['metric']['balanced'],flush=True)
    best=max(stats,key=lambda k:max(e['metric']['balanced']for e in stats[k]['candidates']))
    write0('selection',dict(plan=sha((P0/'plan.json').read_bytes()),prior_prep=prep,choices=chosen,best=best,stats=stats))
    specs={k:(pick(orderings[k],v['extra']),v['lam'],True)for k,v in chosen.items()}
    specs['full']=(np.arange(768),30.,True)
    specs['original']=(np.arange(768),30.,False)
    heads={};out={}
    for label,params in specs.items():
        W,track=update(d,a,*params,check=True);heads[label]=W
        n=len(params[0])
        out[label]=dict(track=track,d=n,correction_bytes=n*W.shape[1]*8,inverse_bytes=n*n*8,
              q24_sha=sha(np.rint(W*2**24).astype('<i8').tobytes()),test={q:subscore(d,lambda A:A@W,'test',src)for q,src in [('mini',['m']),('old',KNOWN),('workflow',['fw','ow'])]})
    assert np.max(abs(heads['original']-heads['full']))<1.e-10
    chosen_bp=json.loads((ROOT/'compete_selection.json').read_bytes())['pick']
    for k in ['linear','residual']:
        f,_=measure(d[3],a,k,chosen_bp[k],4379)
        out[k]=dict(test={q:subscore(d,f,'test',src)for q,src in [('mini',['m']),('old',KNOWN),('workflow',['fw','ow'])]})
        assert out[k]['test']==json.loads((ROOT/'compete.json').read_bytes())[k]['test']
    times=defaultdict(list)
    for j in range(5):
        for k in np.random.default_rng(20261210+j).permutation(list(out)):
            if k in specs:
                t=perf_counter_ns();W,_=update(d,a,*specs[k])
                cost=(perf_counter_ns()-t)/1e9
                assert np.array_equal(heads[k],W)
            else:_,cost=measure(d[3],a,k,chosen_bp[k],4379)
            times[str(k)].append(cost)
    for k,z in out.items():
        z['times']=times[k];print(k,median(z['times']),z['test']['mini']['balanced'],z['test']['mini']['bundle_match'],flush=True)
    write0('measured',out)
if __name__=='__main__':run()
