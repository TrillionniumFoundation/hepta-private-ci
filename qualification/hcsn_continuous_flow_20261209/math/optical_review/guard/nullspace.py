"""R10 independent solver. Pivoted QR in the affine null space of anchor constraints."""
from pathlib import Path
import os
if __name__=='__main__':
    os.sched_setaffinity(0,{2})
for k in ['OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','BLIS_NUM_THREADS']:
    os.environ[k]='1'
import sys
import json
import numpy as np
import scipy
from scipy.linalg import lstsq,solve_triangular
from sklearn.datasets import load_digits
from threadpoolctl import threadpool_info

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'edit'))
import cpu as base
from cpu import SEEDS,ARMS,peak,sha,digest

POLICIES=['fresh','guard_fresh','anchored','guard_anchored']


def split(labels,idx):
    complement=np.setdiff1d(np.arange(len(labels)),idx)
    active=np.delete(complement,np.arange(0,len(complement),5))
    classes=[active[np.flatnonzero(labels[active]==v)] for v in range(10)]
    anchors=np.concatenate([v[:2] for v in classes])
    probe=np.concatenate([v[2:12] for v in classes])
    base_ids=np.setdiff1d(active,np.r_[probe,anchors])
    stream=complement[::5]
    batches=[base_ids]+[stream[labels[stream]//2==g] for g in range(5)]
    assert len(anchors)==20 and len(probe)==100
    assert np.array_equal(np.sort(np.concatenate([idx,probe,anchors,*batches])),np.arange(len(labels)))
    return anchors,probe,batches


def standardized(train):
    m=train.mean(0)
    s=np.sqrt(np.mean((train-m)**2,axis=0))
    assert np.min(s)>1.e-12
    def z(H):
        return np.c_[(H-m)/s,np.ones(len(H))]
    return z


def objective(H,label):
    scaling=standardized(H)
    X=scaling(H)
    Y=2*np.eye(10)[label]-1.
    pen=np.sqrt(.001*len(X))*np.eye(50,51)
    B=np.vstack([X,pen])
    T=np.vstack([Y,np.zeros((50,10))])
    plain,_,rank,_=lstsq(B,T,lapack_driver='gelsy')
    assert rank==51
    return scaling,B,T,plain


class NullFit:
    def __init__(self,B,T,anchor):
        self.B,self.T,self.A=B,T,anchor
        q,r=np.linalg.qr(anchor.T,mode='complete')
        self.Q1,self.N=q[:,:16],q[:,16:]
        self.R=r[:16]
        self.BN=B@self.N
        self.RN=np.linalg.qr(self.BN,mode='r')
        singular=np.linalg.svd(anchor,compute_uv=False)
        self.info=dict(smallest_anchor=float(min(singular)),
                       anchor_condition=float(max(singular)/min(singular)),
                       null_error=peak(anchor@self.N),
                       scaled_null_condition=float(np.linalg.cond(self.RN)))
        assert min(singular)>1.e-10 and self.N.shape==(51,35)
        assert self.info['null_error']<1.e-10

    def solve(self,Y):
        W0=self.Q1@solve_triangular(self.R.T,Y,lower=True)
        C,_,rank,_=lstsq(self.BN,self.T-self.B@W0,lapack_driver='gelsy')
        assert rank==35
        W=W0+self.N@C
        err=peak(self.A@W-Y)
        grad=self.B.T@(self.B@W-self.T)
        dual=solve_triangular(self.R,self.Q1.T@grad)
        station=peak(grad-self.A.T@dual)
        mismatch=int(np.count_nonzero((self.A@W).argmax(1)!=Y.argmax(1)))
        assert max(err,station)<1.e-8 and mismatch==0
        return W,dict(anchor_residual=err,stationarity=station,anchor_label_changes=mismatch,
                     objective=float(np.sum((self.B@W-self.T)**2)))

    def risk(self,W,X,labels,rows):
        # Post-decision diagnostic under fixed current features and anchor equations.
        pred=X@W
        order=np.argsort(-pred,axis=1)
        gap=pred[np.arange(len(pred)),order[:,0]]-pred[np.arange(len(pred)),order[:,1]]
        assert min(gap)>0
        q=X@self.N
        h=solve_triangular(self.RN.T,q.T,lower=True).T
        length=np.linalg.norm(q,axis=1)
        leverage=np.linalg.norm(h,axis=1)
        assert min(length)>0 and min(leverage)>0
        tie_frob=gap/(np.sqrt(2)*length)
        tie_cost=.5*(gap/leverage)**2
        ok=order[:,0]==labels
        # Construct a feasible perturbation for one correctly classified outer row.
        a=int(np.argmin(np.where(ok,tie_cost,np.inf)))
        assert ok[a]
        v=solve_triangular(self.RN,h[a])
        update=self.N@v*(1.01*gap[a]/(2*leverage[a]**2))
        i,j=order[a,:2]
        dW=np.zeros_like(W)
        dW[:,j]=update
        dW[:,i]=-update
        expect=1.01**2*tie_cost[a]
        measured=float(np.sum((self.B@dW)**2))
        alt=X[a]@(W+dW)
        error=peak(self.A@dW)
        assert abs(measured-expect)<1e-10*max(1.,expect)
        assert alt[j]>alt[i] and alt.argmax()!=labels[a] and error<1.e-10
        return dict(n=len(X),initially_correct=int(ok.sum()),min_row_norm=float(length.min()),
                    fraction_outside_rowspace=float(np.min(length/np.linalg.norm(X,axis=1))),
                    median_minimum_frobenius=float(np.median(tie_frob)),
                    median_minimum_objective=float(np.median(tie_cost)),
                    correct_with_cost_below_001=int(np.sum(ok&(tie_cost<.01))),
                    witness=dict(image=int(rows[a]),winner=int(i),runner_up=int(j),gap=float(gap[a]),
                             minimum_objective=float(tie_cost[a]),increment=measured,
                             new_winner=int(alt.argmax()),new_gap=float(alt[i]-alt[j]),
                             max_anchor_delta=error,gradient_cross_term=float(
                                 2*np.sum((self.B@W-self.T)*(self.B@dW)))))


def classes(scores):
    return scores.argmax(1).astype('u1')


def judge(old,new,labels,arrival):
    target=2*np.eye(10)[labels]-1.
    prev=(classes(old)==labels)
    cand=(classes(new)==labels)
    mask=labels//2!=arrival
    total=int(cand.sum()-prev.sum())
    outside=int(cand[mask].sum()-prev[mask].sum())
    loss0=np.sum((old-target)**2,axis=1)
    loss1=np.sum((new-target)**2,axis=1)
    difference=float(loss1.sum()-loss0.sum())
    checks=[total>=0,outside>=0,difference<0]
    return dict(approval=all(checks),tests=[int(x) for x in checks],delta=total,
                nonarrival_delta=outside,loss_change=difference,
                probe_loss_increased_rows=int(np.sum(loss1>loss0)))


def fold(X,Y,idx,seed,table,saved):
    anchor,probe,batches=split(Y,idx)
    prefix=f'{seed}_{idx[0]}'
    saved[prefix+'_anchor']=anchor
    saved[prefix+'_probe']=probe
    docs=[dict(arm=a,start=int(idx[0]),n=len(idx),seed=seed,steps=[]) for a in ARMS]
    states=[{} for a in ARMS]
    orig=[]
    active=[]
    for step,batch in enumerate(batches):
        active.extend(batch.tolist())
        x,y=X[active],Y[active]
        P=base.centers(x,y,seed,range(10),True)
        H=base.design(x,P,table,True)
        Ha=base.design(X[anchor],P,table,True)
        Hp=base.design(X[probe],P,table,True)
        # Fixed features for holdout, no outer labels in any candidate or judgment.
        Hx=base.design(X[idx],P,table,True)
        for r,arm in enumerate(ARMS):
            tag=prefix+'_'+arm
            doc=docs[r]
            state=states[r]
            z,B,T,W=objective(H[r],y)
            za,zp,zx=map(z,[Ha[r],Hp[r],Hx[r]])
            if not step:
                scores=(za@W,zp@W,classes(zx@W))
                orig.append(scores)
                for policy in POLICIES:
                    state[policy]=scores
                doc['initial_correct']=int(np.sum(scores[2]==Y[idx]))
                doc['n_initial']=len(y)
                saved[tag+'_initial']=scores[2]
                continue
            g=step-1
            protect=Y[anchor]//2!=g
            system=NullFit(B,T,za[protect])
            row=dict(n_train=len(y),condition=system.info,paths={})
            records=[]
            for j,policy in enumerate(POLICIES):
                old_a,old_p,previous=state[policy]
                if j>=2:
                    candidate,info=system.solve(old_a[protect])
                else:
                    candidate=W
                    info={}
                new_a=za@candidate
                new_p=zp@candidate
                decision=judge(old_p,new_p,Y[probe],g)
                approve=j%2==0 or decision['approval']
                # All outer scores, sensitivities and counterexamples are post-decision.
                proposed=classes(zx@candidate)
                if approve:
                    state[policy]=(new_a,new_p,proposed)
                installed_a,_,installed=state[policy]
                held=Y[idx]
                outside=held//2!=g
                ok=previous==held
                go=proposed==held
                now=installed==held
                diagnostics=dict(accepted=int(approve),total=int(np.sum(now)),
                     lost=int((ok&~now&outside).sum()),gained=int((~ok&now&outside).sum()),
                     proposed_gain=int(go.sum()-ok.sum()),
                     proposed_outside_gain=int(go[outside].sum()-ok[outside].sum()),
                     outside_top1_changes=int(np.sum(outside&(previous!=installed))),
                     original_anchor_prediction_changes=int(np.sum(classes(installed_a)!=classes(orig[r][0]))),
                     original_anchor_logit_absmax=peak(installed_a-orig[r][0]),
                     judged=decision)
                if j>=2:
                    diagnostics['solution']=info
                    diagnostics['risk']=system.risk(candidate,zx[outside],held[outside],idx[outside])
                row['paths'][policy]=diagnostics
                records.append(np.stack([proposed,installed]))
            saved[f'{tag}_{step}']=np.stack(records)
            doc['steps'].append(row)
    return docs


def run():
    x,y=load_digits(return_X_y=True)
    assert sha(x.astype('u1').tobytes()+y.astype('u1').tobytes())==base.INPUT
    assert os.sched_getaffinity(0)=={2} and all(t['num_threads']==1 for t in threadpool_info())
    X=x/8.-1.
    table,checks=base.price()
    saved=dict(labels=y.astype('u1'))
    doc=dict(input_sha=base.INPUT,policies=POLICIES,device_affinity=[2],
             numpy=np.__version__,scipy=scipy.__version__,reference_table=checks,
             table_sha=digest(table),folds=[])
    for seed in SEEDS:
        for idx in np.array_split(np.arange(len(y)),5):
            doc['folds'].extend(fold(X,y,idx,seed,table,saved))
            print(seed,idx[0],'ok',flush=True)
    path=HERE/'HELD.npz'
    with path.open('xb') as f:
        np.savez_compressed(f,**saved)
    doc['predictions_sha']=sha(path.read_bytes())
    with (HERE/'CPU.json').open('x') as f:
        json.dump(doc,f,separators=(',',':'),allow_nan=False)


if __name__=='__main__':
    run()

