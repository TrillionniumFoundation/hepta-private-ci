"""Nonlinear receiver-rate inversion and constrained direct inter-layer wall editing."""
import argparse
import hashlib
import json
from pathlib import Path
import time

import numpy as np
from scipy.integrate import cumulative_simpson
from scipy.interpolate import CubicHermiteSpline,PchipInterpolator
from scipy.linalg import null_space
from scipy.optimize import brentq
from scipy.special import expit,ndtr,log_ndtr


def fingerprint(v):
    return hashlib.sha256(np.ascontiguousarray(v).tobytes()).hexdigest()


class Receiver:
    def __init__(self,table):
        q=np.linspace(0,2,8193)
        e=CubicHermiteSpline(table['knots'],table['equity'],table['slope'])(q)
        put=np.exp(-table['gamma']*np.log1p(q))/table['gamma']
        self.z=PchipInterpolator(q,cumulative_simpson(1/np.sqrt(.22**2+4*(.025*e+.018*put)),x=q,initial=0.))
        self.d=self.z(.2)
        self.wall_range=.18
        self.value=1.38

    def cdf(self,d,t):
        mu=-.25
        return ndtr((-d-mu*t)/np.sqrt(t))+np.exp(-2*mu*d+log_ndtr((mu*t-d)/np.sqrt(t)))

    def rates(self,logits,n):
        logwall=self.wall_range*np.tanh(logits/self.wall_range)
        x=self.value*np.exp(-logwall)-1.
        return self.cdf(self.z(x)+(n-1)*self.d,1-(n-1)*.08)

    def inverse(self,q,n):
        span=self.wall_range*(1-1.e-6)
        xlo=self.value*np.exp(-span)-1
        xhi=self.value*np.exp(span)-1
        t=1-(n-1)*.08; offset=(n-1)*self.d
        low=self.cdf(self.z(xhi)+offset,t);high=self.cdf(self.z(xlo)+offset,t)
        goal=np.clip(q,low,high)
        f=lambda d:self.cdf(d+offset,t)-goal
        zz=brentq(f,self.z(xlo),self.z(xhi),xtol=1.e-14)
        xx=brentq(lambda x:self.z(x)-zz,xlo,xhi,xtol=1.e-14)
        return self.wall_range*np.arctanh(np.log(self.value/(1+xx))/self.wall_range),bool(goal!=q)


def train_keys(data,cell,rng):
    result={}
    for part in ('train','test'):
        channels=[data[part+'_'+name].reshape(len(data[part+'_'+name]),-1) for name in ('acc','gyro')]
        raw=np.concatenate(channels,axis=1)
        if part=='train':project=rng.normal(size=(raw.shape[1],24))/np.sqrt(raw.shape[1])
        x=.10+.80*expit(raw@project)
        k=cell.cdf(cell.z(x),1.)
        if part=='train':mean=k.mean(0);std=k.std(0).clip(1.e-8)
        result[part]=np.c_[(k-mean)/std,np.ones(len(k))]
    return result


def direct_weights(rows,targets,metric):
    # Whiten before SVD to avoid squaring the condition number.
    l=np.linalg.cholesky(metric)
    transformed=np.linalg.solve(l,rows.T).T
    sol=np.linalg.lstsq(transformed,targets,rcond=1.e-12)[0]
    return np.linalg.solve(l.T,sol)


def main(data,table):
    rng=np.random.default_rng(81306)
    cell=Receiver(table);key=train_keys(data,cell,rng)
    train,test=key['train'],key['test']
    order=rng.permutation(len(train));anchors=order[:8];edits=order[8:25]
    anchor=train[anchors];null=null_space(anchor)
    w=null@rng.normal(size=null.shape[1])
    w*=.052/np.max(abs(train@w))
    cov=train.T@train/len(train)+.001*np.eye(train.shape[1])
    controls={'euclidean':np.eye(train.shape[1]),'distribution':cov}
    n=1+np.arange(len(edits))%2
    hold_n=[np.full(len(test),k) for k in [1,2]]
    truth=np.stack([cell.rates(test@w,v) for v in hold_n])
    original=np.stack([cell.rates(np.zeros(len(test)),v) for v in hold_n])
    cases=[]
    for m in [8,17]:
        rows=np.r_[anchor,train[edits[:m]]]
        targets=cell.rates(train[edits[:m]]@w,n[:m])
        for trials in [0,256,4096]:
            repetitions=1 if trials==0 else 80
            stats={name:[] for name in controls}
            nclip=0
            for _ in range(repetitions):
                values=targets if trials==0 else rng.binomial(trials,targets)/trials
                inversion=[cell.inverse(q,int(k)) for q,k in zip(values,n[:m])]
                nclip+=sum(c for _,c in inversion)
                y=np.r_[np.zeros(8),[x for x,_ in inversion]]
                for name,metric in controls.items():
                    fit=direct_weights(rows,y,metric)
                    prediction=np.stack([cell.rates(test@fit,v) for v in hold_n])
                    stats[name].append([float(np.mean(abs(prediction-truth))),float(np.max(abs(prediction-truth))),
                        float(np.max(abs(cell.rates(anchor@fit,1)-cell.rates(np.zeros(8),1)))),
                        float(np.max(abs(cell.rates(train[edits[:m]]@fit,n[:m])-targets))),
                        float(np.linalg.norm(fit-w))])
            by={}
            for name,entries in stats.items():
                mat=np.array(entries)
                by[name]=dict(mean=mat.mean(0).tolist(),median=np.median(mat,axis=0).tolist(),
                              max=mat.max(0).tolist())
            cases.append(dict(edits=m,trials_per_key=trials,replicates=repetitions,rank=int(np.linalg.matrix_rank(rows)),
                             condition=np.linalg.cond(rows),fraction_frequency_outside_interval=nclip/(m*repetitions),models=by))
    # Same key, opposite requested logits. Rank feasibility test must reject.
    repeated=np.stack([train[edits[0]],train[edits[0]]])
    wbad=direct_weights(repeated,np.array([.04,-.04]),np.eye(train.shape[1]))
    bad=float(np.max(abs(repeated@wbad-np.array([.04,-.04]))))
    assert bad>=.039999 and cases[3]['models']['euclidean']['max'][0]<1.e-10
    return dict(cohort=[len(train),len(test)],subjects={s:sorted(np.unique(data[s+'_subject']).tolist()) for s in ['train','test']},
                rates_supervision='synthetic teacher on real sensor keys',width=train.shape[1],
                train_key_hash=fingerprint(train),test_key_hash=fingerprint(test),teacher_sha256=fingerprint(w),
                anchor_indices=anchors.tolist(),edit_indices=edits.tolist(),teacher_max_train_logit=float(np.max(abs(train@w))),
                feature_domain='fixed 0..2 cubic price interpolant and 8193-node cumulative Simpson coordinate',
                baseline_test_mae=float(abs(original-truth).mean()),different_key_target_residual=bad,
                metric_order=['test_mean_abs_rate_error','worst_test_rate_error','max_anchor_rate_change','max_edit_error_to_true_target','weight_l2_to_teacher'],
                cases=cases)


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('cohort',type=Path);p.add_argument('table',type=Path);p.add_argument('out',type=Path)
    args=p.parse_args();assert hashlib.sha256(args.cohort.read_bytes()).hexdigest()=='b06df126f700ed3418a95bff6b334be3941dfa090cddd3515612fe3093ab5e36'
    result=main(dict(np.load(args.cohort)),json.loads(args.table.read_text()))
    args.out.write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
