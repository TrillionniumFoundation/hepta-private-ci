"""R11 independent CPU replay. Reuse the integral R9 table and classwise prototypes."""
import os,sys,json
from pathlib import Path
if __name__=='__main__': os.sched_setaffinity(0,{2})
for lib in ('OPENBLAS','MKL','OMP','BLIS'): os.environ[lib+'_NUM_THREADS']='1'
import numpy as np
from scipy.linalg import lstsq
from scipy.special import logsumexp
from sklearn.datasets import load_digits
from threadpoolctl import threadpool_info
from itertools import combinations
from hashlib import sha256

HERE=Path(__file__).resolve().parent
STUDY=HERE.parents[1]/'optical_study'
sys.path.insert(0,str(HERE.parent/'edit'))
import cpu as base

MODES=['old','fixed','updated','unrestricted']
ARRANGEMENTS=['adjacent','matched']
hashfile=lambda p:sha256(p.read_bytes()).hexdigest()

def fit(H,T):
    # Include an unpenalised intercept in the pivoted QR, with no normal equations.
    scale=np.std(H,axis=0)
    assert np.min(scale)>0 and H.shape[1]==50
    center=np.mean(H,axis=0)
    A=np.column_stack([(H-center)/scale,np.ones(len(H))])
    B=np.vstack([A,np.sqrt(.001*len(H))*np.eye(50,51)])
    V=np.vstack([T,np.zeros((50,T.shape[1]))])
    W,_,rank,_=lstsq(B,V,lapack_driver='gelsy')
    assert rank==51 and abs(B.T@(B@W-V)).max()<1e-8
    return lambda Z:(Z-center)/scale@W[:-1]+W[-1]

def match(s,y):
    # Stable sort the complete edge list once, then greedily consume feasible edges.
    M=np.eye(10)[y].T
    cross=M@s/M.sum(axis=1)[:,None]
    score=cross+cross.T
    order=sorted(combinations(range(10),2),key=lambda e:(-score[e],e))
    result=[]; gap=[]
    while order:
        (i,j)=order[0]
        if len(order)>1:gap.append(float(score[i,j]-score[order[1]]))
        result.append([i,j])
        order=[(p,q) for p,q in order if not {p,q}&{i,j}]
    assert len(result)==5
    return result,min(gap)

def step(t):
    # c=1-exp(-.15 t). Equivalent factored loss contact on the open interval.
    def contact(v):
        q=-np.expm1(-.15*np.clip(v,0,1))
        return q*q*(2.+q*(q-4.)/3.)
    p=contact(t); q=contact(1.-t)
    return p/(p+q)

def gate(scores,pair):
    rest=np.delete(scores,pair,axis=1)
    p=step(20*(scores[:,pair,None]-rest[:,None,:])).prod(axis=2)
    return p[:,0]+(1.-p[:,0])*p[:,1]

def add(scores,pair,z):
    i,j=pair
    b=gate(scores,pair)
    e=2*z-(scores[:,i]-scores[:,j])
    hyp=np.hypot(e,1.e-4)
    # Avoid subtraction of near equals when e has large magnitude.
    large=(hyp+abs(e))/2
    small=2.5e-9/large
    inc=b[:,None]*np.stack([np.where(e>=0,large,small),np.where(e>=0,small,large)],axis=1)
    assert np.all(inc>=0)
    return inc,b

def top(s): return np.argmax(s,axis=1).astype('u1')
def ties(s): return int(sum((s==s.max(axis=1,keepdims=True)).sum(axis=1)>1))

def training(X,Y,old,stream,held,seed,table):
    # All training functions see only old and incoming labels.
    ids=np.r_[old,stream]
    assert np.array_equal(np.sort(np.r_[ids,held]),np.arange(len(Y)))
    init=base.centers(X[old],Y[old],seed,range(10),True)
    after=base.centers(X[ids],Y[ids],seed,range(10),True)
    H0=base.design(X,init,table,True)
    H1=base.design(X,after,table,True)
    result=[]
    for k,arm in enumerate(base.ARMS):
        labels=Y[old]
        classifier=fit(H0[k,old],2*np.eye(10)[labels]-1)
        old_score=classifier(H0[k,old])
        initial=classifier(H0[k,held])
        greedy,min_gap=match(old_score,labels)
        groups=[[[i,i+1] for i in range(0,10,2)],greedy]
        fits={}
        for pair in sorted(set(tuple(p) for partition in groups for p in partition)):
            org=old[np.isin(labels,pair)]
            both=ids[np.isin(Y[ids],pair)]
            cols=np.r_[tuple(np.arange(5*c,5*c+5) for c in pair)]
            # Classwise initialization, means, distances and temporal features factor by column.
            fresh=base.centers(X[both],Y[both],seed,pair,True)
            assert np.array_equal(after[cols],fresh)
            P=init.copy()
            P[cols]=fresh
            design=H0[k].copy()
            design[:,cols]=H1[k][:,cols]
            idx=np.r_[both,held]
            Q=base.design(X[idx],P,table,False)[k]
            assert base.peak(design[idx]-Q)<1.e-10
            fits[pair]=[]
            for rows,D in ((org,H0[k]),(both,H0[k]),(both,design)):
                target=np.where(Y[rows]==pair[0],1.,-1.)[:,None]
                z=fit(D[rows],target)(D[held])[:,0]
                fits[pair].append(z)
        result.append((arm,initial,groups,fits,min_gap))
    return result

def evaluate(v,pairs,fits,target):
    pred=top(v)
    n=len(v)
    raw=np.empty((4,5,n),'u1')
    part=np.empty(10,'u1')
    for j,p in enumerate(pairs):part[p]=j
    inside=int(sum((pred!=target)&(part[pred]==part[target])))
    current=[v.copy() for _ in MODES]
    report=[]
    support=np.zeros(n,int)
    check=dict(full=0,ramp=0,zero_on_route=0,nonzero_gate_outside=0,max_gap_identity_error=0.,
               max_current_gate_error=0.,max_reverse_error=0.,min_top_gap=float('inf'))
    mode_info=[dict(ties=0,changes=0,outside=0,outside_nll_up=0,outside_nll_sum=0.,outside_nll_max=0.,
                    outside_true_score_changes=0,outside_logits_changed=0,
                    routed_gap_override=0,outside_correctness_changed=0) for _ in MODES]
    for g,pair in enumerate(pairs):
        i,j=pair
        route=part[pred]==g
        out=part[target]!=g
        b=gate(v,pair)
        support+=b>0
        check['full']+=int(sum(b==1))
        check['ramp']+=int(sum((b>0)&(b<1)))
        check['zero_on_route']+=int(sum(route&(b==0)))
        check['nonzero_gate_outside']+=int(sum(~route&(b>0)))
        assert np.all((b>=0)&(b<=1))
        margin=v[:,pair].max(1)-np.delete(v,pair,axis=1).max(1)
        assert np.all((b>0)==(margin>0)) and np.all((b==1)==(margin>=.05))
        outcomes=[]
        for k,cur in enumerate(current):
            z=fits[tuple(pair)][min(k,2)]
            before=cur.copy()
            prev=top(before)
            if k<3:
                inc,b=add(v,pair,z)
                actual,_=add(cur,pair,z)
                check['max_current_gate_error']=max(check['max_current_gate_error'],base.peak(inc-actual))
                cur[:,pair]+=inc
                D=v[:,i]-v[:,j]
                wanted=(1-b)*D+2*b*z
                check['max_gap_identity_error']=max(check['max_gap_identity_error'],base.peak(cur[:,i]-cur[:,j]-wanted))
                assert np.array_equal(cur[~route],before[~route])
                assert np.array_equal(np.delete(cur,pair,axis=1),np.delete(before,pair,axis=1))
            else:
                cur[:,i]=z
                cur[:,j]=-z
            new=top(cur)
            raw[k,g]=new
            lost=(prev==target)&(new!=target)
            gain=(prev!=target)&(new==target)
            outcomes.append(list(map(int,[(new==target).sum(),lost.sum(),gain.sum(),
                       (lost&out).sum(),(gain&out).sum(),((prev!=new)&out).sum(),
                       (part[pred]!=part[new]).sum()])))
            ix=np.arange(n)
            true_change=cur[ix,target]-before[ix,target]
            delta=logsumexp(cur,axis=1)-logsumexp(before,axis=1)-true_change
            d=mode_info[k]
            d['ties']+=ties(cur)
            d['changes']+=int(sum(prev!=new))
            d['outside']+=int(sum(out))
            d['outside_nll_up']+=int(sum((delta>1e-12)&out))
            d['outside_nll_sum']+=float(sum(delta[out]))
            d['outside_nll_max']=max(d['outside_nll_max'],float(delta[out].max()))
            d['outside_true_score_changes']+=int(sum((true_change!=0)&out))
            d['outside_logits_changed']+=int(sum(np.any(cur!=before,axis=1)&out))
            d['outside_correctness_changed']+=int(sum(((prev==target)!=(new==target))&out))
            d['routed_gap_override']+=int(sum(route&(new!=np.where(z>=0,i,j))))
            if k<3:
                assert d['outside_true_score_changes']==d['outside_correctness_changed']==0
                assert np.array_equal(part[new],part[pred]) and min(delta[out])>=-1e-12
                top2=np.sort(cur,axis=1)[:,-2:]
                check['min_top_gap']=min(check['min_top_gap'],float((top2[:,1]-top2[:,0]).min()))
        report.append(outcomes)
    assert support.max()<=1
    assert check['full']+check['ramp']+check['zero_on_route']==n
    # Re-evaluate all gates from current scores and in reverse installation order.
    for k in range(3):
        rev=v.copy()
        for pair in reversed(pairs):
            inc,_=add(rev,pair,fits[tuple(pair)][k])
            rev[:,pair]+=inc
        check['max_reverse_error']=max(check['max_reverse_error'],base.peak(rev-current[k]))
    assert max(check[k] for k in ['max_current_gate_error','max_reverse_error','max_gap_identity_error'])<1.e-12
    return [pairs,inside,report],raw,[check,mode_info]


def synthetic():
    r=np.zeros((4,10))
    r[0,[0,2]]=1.
    r[1,[0,1]]=1.
    r[2,[0,1]]=[.03,.01]
    r[3,[0,1]]=[.05,.025]
    inc,b=add(r,[0,1],np.full(4,-1.))
    after=r.copy()
    after[:,[0,1]]+=inc
    assert list(top(r))==[0]*4 and list(top(after))==[0,1,1,1]
    assert b[0]==0 and b[1]==1 and 0<b[2]<1 and b[3]==1
    assert np.array_equal(r[0],after[0])
    return dict(gates=b.tolist(),before=top(r).tolist(),after=top(after).tolist())

def main():
    assert os.sched_getaffinity(0)=={2} and all(t['num_threads']==1 for t in threadpool_info())
    X,Y=load_digits(return_X_y=True)
    assert base.sha(X.astype('u1').tobytes()+Y.astype('u1').tobytes())==base.INPUT
    table,check=base.price()
    old_source=HERE.parent/'edit'/'HELD.npz'
    assert hashfile(old_source)==json.loads((HERE.parent/'edit'/'CPU.json').read_bytes())['held_sha']
    earlier=np.load(old_source,allow_pickle=False)
    header=dict(input=base.INPUT,prior=hashfile(old_source),table=base.digest(table),reference=check,
                modes=MODES,groups=ARRANGEMENTS,synthetic=synthetic(),folds=[],details=[])
    held=dict(labels=Y.astype('u1'))
    for seed in base.SEEDS:
        for idx in np.array_split(np.arange(len(X)),5):
            comp=np.delete(np.arange(len(X)),idx)
            incoming=comp[::5]
            old=np.setdiff1d(comp,incoming)
            assert len(np.intersect1d(old,idx))==0 and len(np.intersect1d(incoming,idx))==0
            for arm,v,groups,fits,gap in training(X/8.-1.,Y,old,incoming,idx,seed,table):
                key=f'{seed}_{idx[0]}_{arm}'
                pred=top(v)
                assert np.array_equal(earlier[f'{seed}_{idx[0]}_0_{arm}'][0],pred)
                record=[int(idx[0]),seed,arm,int(sum(pred==Y[idx])),ties(v)]
                arr=[]; info=[]
                for p in groups:
                    r,q,c=evaluate(v,p,fits,Y[idx])
                    record.append(r); arr.append(q); info.append(c)
                header['folds'].append(record)
                header['details'].append([gap,info])
                held[key+'_initial']=pred
                held[key]=np.stack(arr)
            print(seed,idx[0],flush=True)
    assert len(header['folds'])==45
    file=HERE/'HELD.npz'
    np.savez_compressed(file,**held)
    header['predictions_sha']=hashfile(file)
    (HERE/'CPU.json').write_text(json.dumps(header,separators=(',',':'),allow_nan=False)+'\n')

if __name__=='__main__':main()

