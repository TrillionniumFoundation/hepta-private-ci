"""A preregistered, 72-port-measurement comparison on subject-held activity data."""
import argparse
from hashlib import sha256
import io
import json
import platform
from pathlib import Path
import time
from zipfile import ZipFile

import numpy as np
import scipy
from scipy.integrate import cumulative_trapezoid, quad
from scipy.interpolate import CubicHermiteSpline
from scipy.linalg import solve
from scipy.optimize import minimize
from scipy.special import expit, ndtr
from sklearn.metrics import accuracy_score, balanced_accuracy_score, f1_score


def digest(data):
    return sha256(data).hexdigest()


def signals(z, split):
    prefix = 'UCI HAR Dataset/' + split + '/'
    def read(name):
        return np.loadtxt(io.BytesIO(z.read(prefix + name)))
    labels = read('y_' + split + '.txt').astype(int) - 1
    subjects = read('subject_' + split + '.txt').astype(int)
    indices = np.sort(np.concatenate([np.flatnonzero((subjects == s) & (labels == y))[::4]
                                      for s in np.unique(subjects) for y in np.unique(labels)]))
    rows = []
    for stream in ['body_acc', 'body_gyro', 'total_acc']:
        for axis in 'xyz':
            array = read(f'Inertial Signals/{stream}_{axis}_{split}.txt')[indices].reshape(-1, 2, 64)
            stats = [array.mean(-1), array.std(-1), np.abs(np.diff(array, axis=-1)).mean(-1),
                     array[..., -16:].mean(-1) - array[..., :16].mean(-1)]
            rows.append(np.stack(stats, axis=-1))
    return np.concatenate(rows, axis=1), subjects[indices], labels[indices], indices


def moments(x):
    return x.mean(0), np.maximum(x.std(0), 1e-5)


def soft_distances(raw, mu, sd):
    return .04 + .72 * expit(np.clip((raw - mu) / sd, -8, 8))


def event(z, horizon):
    drift = -.25
    sd = np.sqrt(horizon)
    first = (-z - drift*horizon)/sd
    second = (drift*horizon-z)/sd
    reflected = np.exp(-2*drift*z)*ndtr(second)
    prob = ndtr(first)+reflected
    # Equal weighted Gaussian densities in the two reflection terms.
    derivative = -2*np.exp(-first*first/2)/(np.sqrt(2*np.pi)*sd)-2*drift*reflected
    return prob, derivative


class PriceTable:
    def __init__(self, data):
        j = json.loads(data)
        self.equity = CubicHermiteSpline(j['knots'],j['equity'],j['slope'])
        self.gamma = j['gamma']
        self.grid = np.linspace(0, 1.8, 3601)
        self.basis = self.components(self.grid)
    def components(self, x):
        return np.array([self.equity(x), np.power(1+x, -self.gamma)/self.gamma])
    def metrics(self, log_gain, brownian):
        gain = np.array([.025, .018])*np.exp(log_gain)
        if brownian:
            v = .22**2 + 4*gain@self.components(.35)
            return self.grid/np.sqrt(v), None
        variability = .22**2 + 4*gain @ self.basis
        coordinate = cumulative_trapezoid(1/np.sqrt(variability), self.grid, initial=0)
        tangent = cumulative_trapezoid(-2*gain[:,None]*self.basis/(variability**1.5),
                                       self.grid, axis=-1, initial=0)
        return coordinate, tangent
    def features(self, x, mode, log_gain, grad=False):
        coordinate, tangent = self.metrics(log_gain, mode=='brownian')
        at = lambda a, table: np.interp(a, self.grid, table)
        first, first_deriv = event(at(x, coordinate), .8)
        x_next = np.roll(x, -1, axis=-1)
        scale = np.ones_like(first) if mode=='uncoupled' else .65+.70*first
        raw_margin = (1+x_next)/scale-1
        margin = np.clip(raw_margin, 0., 1.8)
        counts = np.array([1,1,2,3])
        active = np.array([.5,1.2,1.5,2.4])-(counts-1)*.08
        z = at(margin, coordinate)+(counts-1)*at(.2, coordinate)
        out, out_deriv = event(z, active)
        flatten = lambda a: a.reshape(a.shape[0], -1)
        details = {'wall_fraction':float(np.mean(raw_margin<=0)),
                   'upper_clip_fraction':float(np.mean(raw_margin>=1.8)),
                   'feature_effective_rank':None,
                   'stage1_mean':float(first.mean()),'stage2_tail_mean_by_type':out.mean(axis=(0,1)).tolist()}
        if not grad:
            return flatten(out), details
        slopes = np.diff(coordinate)/np.diff(self.grid)
        slope = slopes[np.clip(np.searchsorted(self.grid, margin, side='right')-1,0,len(slopes)-1)]
        jac=[]
        for table in tangent:
            dscale = .70*first_deriv*at(x, table)
            dm = -(1+x_next)/scale**2*dscale*((raw_margin>0)&(raw_margin<1.8))
            dz=at(margin, table)+slope*dm+(counts-1)*at(.2, table)
            jac.append(flatten(out_deriv*dz))
        return flatten(out), np.asarray(jac), details


def fit(features, labels):
    mu, sd = moments(features)
    x=(features-mu)/sd
    y=np.eye(6)[labels]
    intercept=y.mean(0)
    w=solve(x.T@x+np.eye(x.shape[1]),x.T@(y-intercept),assume_a='pos')
    return mu,sd,w,intercept


def objective(theta, table, x, labels):
    feature,jac,_=table.features(x, 'financial', theta, True)
    mu,sd,w,b=fit(feature, labels)
    standardized=(feature-mu)/sd
    error=standardized@w+b-np.eye(6)[labels]
    norm=error.size
    value=(np.square(error).sum()+np.square(w).sum())/norm+1e-5*(theta@theta)
    # Envelope theorem for the ridge minimizer; propagate through training standardization.
    grads=[]
    for i,df in enumerate(jac):
        dfc=df-df.mean(0)
        dsd=np.mean(standardized*dfc,axis=0)
        dsd[feature.std(0)<1e-5]=0
        derivative=(dfc-standardized*dsd)/sd
        grads.append(2*np.sum(error*(derivative@w))/norm+2e-5*theta[i])
    return float(value), np.array(grads)


def evaluate(table, mode, theta, raw, x, ys, subjects):
    feat = lambda i: (raw[i].reshape(len(raw[i]), -1),{}) if mode=='raw' else table.features(x[i],mode,theta)
    t=time.perf_counter()
    train,_=feat(0)
    feature_sec=time.perf_counter()-t
    t=time.perf_counter()
    mu,sd,w,b=fit(train,ys[0])
    head_sec=time.perf_counter()-t
    t=time.perf_counter()
    test, details=feat(1)
    prediction=((test-mu)/sd@w+b).argmax(1)
    inference_sec=time.perf_counter()-t
    y=ys[1];sub=subjects[1]
    eig=np.linalg.svd((test-mu)/sd,compute_uv=False)**2
    freq=eig/eig.sum()
    details['feature_effective_rank']=float(np.exp(-np.sum(freq*np.log(np.maximum(freq,1e-100)))))
    per_subject={str(s):float(np.mean(prediction[sub==s]==y[sub==s])) for s in np.unique(sub)}
    metrics=dict(accuracy=accuracy_score(y,prediction),balanced_accuracy=balanced_accuracy_score(y,prediction),
                 macro_f1=f1_score(y,prediction,average='macro'),subject_accuracy=per_subject,
                 subject_mean=np.mean(list(per_subject.values())),feature_seconds=feature_sec,
                 ridge_seconds=head_sec,inference_seconds=inference_sec,diagnostics=details)
    return metrics,prediction,{'mu':mu,'sd':sd,'w':w,'b':b,'log_gain':theta}


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('zip',type=Path);ap.add_argument('table',type=Path);ap.add_argument('out',type=Path)
    args=ap.parse_args();args.out.mkdir(parents=True,exist_ok=True)
    st=time.perf_counter()
    zbits=args.zip.read_bytes();assert digest(zbits)=='c00b803081a5c797cd5e4b83700a9810b38d53d9d84e01917e090e1fdbc81031'
    tablebits=args.table.read_bytes();assert digest(tablebits)=='c5d1dc823f4c084753be929caa5dc64f4646b500a32fd41aa1b86204a6eb7471'
    with ZipFile(io.BytesIO(zbits)) as outer:
        with ZipFile(io.BytesIO(outer.read('UCI HAR Dataset.zip'))) as d:
            panels=[signals(d,split) for split in ['train','test']]
    raw,subjects,ys,indices=list(zip(*panels))
    assert len(set(subjects[0])&set(subjects[1]))==0
    mu,sd=moments(raw[0]);x=[soft_distances(q,mu,sd) for q in raw]
    table=PriceTable(tablebits);zero=np.zeros(2);metric,_=table.metrics(zero,False)
    quadrature=max(abs(np.interp(q,table.grid,metric)-quad(
        lambda u:1/np.sqrt(.22**2+4*np.array([.025,.018])@table.components(u)),0,q,
        epsabs=1e-12)[0]) for q in [.02,.20,.35,.52525,.72481,1.2,1.75])
    data_prep_seconds=time.perf_counter()-st
    t=time.perf_counter()
    loss,gradient=objective(zero,table,x[0],ys[0])
    delta=2e-5
    fd=[(objective(delta*j,table,x[0],ys[0])[0]-objective(-delta*j,table,x[0],ys[0])[0])/(2*delta) for j in np.eye(2)]
    assert np.max(np.abs(gradient-fd))<5e-7
    gradient_check_seconds=time.perf_counter()-t
    t=time.perf_counter()
    opt=minimize(objective,zero,args=(table,x[0],ys[0]),method='L-BFGS-B',jac=True,
                 bounds=[(-1.5,1.5)]*2,options={'maxiter':35,'ftol':1e-12,'gtol':1e-9})
    opt_seconds=time.perf_counter()-t
    scores={};saved=dict(input_mean=mu,input_sd=sd,test_labels=ys[1],test_subjects=subjects[1],test_indices=indices[1],
                         train_indices=indices[0])
    for label,mode,theta in [('raw','raw',zero),('brownian','brownian',zero),('uncoupled','uncoupled',zero),
                             ('financial','financial',zero),('trained_gain','financial',opt.x)]:
        scores[label],pred,weights=evaluate(table,mode,theta,raw,x,ys,subjects)
        saved[label+'_prediction']=pred
        for field,a in weights.items():saved[label+'_'+field]=a
    rng=np.random.default_rng(81306);uids=np.unique(subjects[1]);n=len(uids);draw=rng.integers(0,n,(10000,n))
    paired={}
    for label in ['brownian','raw','uncoupled','trained_gain']:
        get=lambda arm:np.array([scores[arm]['subject_accuracy'][str(s)] for s in uids])
        v=get('financial')-get(label)
        paired[label]={'window_accuracy_delta':scores['financial']['accuracy']-scores[label]['accuracy'],
                       'subject_mean_delta':v.mean(),'subject_delta':v.tolist(),
                       'cluster_interval':np.quantile(v[draw].mean(axis=1),[.025,.975]).tolist()}
    passed=all(paired[k]['window_accuracy_delta']>=.01 and paired[k]['cluster_interval'][0]>0 for k in ['brownian','raw'])
    np.savez_compressed(args.out/'held_predictions_and_parameters.npz',**saved)
    results=dict(data_url='https://archive.ics.uci.edu/static/public/240/human+activity+recognition+using+smartphones.zip',
                 archive_sha256=digest(zbits),price_table_sha256=digest(tablebits),parameters_predictions_sha256=digest((args.out/'held_predictions_and_parameters.npz').read_bytes()),
                 per_split=[{'n':len(y),'subjects':np.unique(s).tolist(),'class_counts':np.bincount(y).tolist()} for s,y in zip(subjects,ys)],
                 runtime=dict(python=platform.python_version(),numpy=np.__version__,scipy=scipy.__version__,processor=platform.machine(),device='CPU',blas_threads=1),
                 data_prep_seconds=data_prep_seconds,gradient_check_seconds=gradient_check_seconds,max_coordinate_quadrature_error=quadrature,
                 fit_gain=dict(success=bool(opt.success),message=str(opt.message),iterations=int(opt.nit),evaluations=int(opt.nfev),
                               initial_obj=loss,final_obj=float(opt.fun),initial_gradient=gradient.tolist(),independent_fd=fd,
                               log_gain=opt.x.tolist(),gains=(np.exp(opt.x)*np.array([.025,.018])).tolist(),seconds=opt_seconds),
                 arms=scores,financial_minus_controls=paired,primary_pass=passed)
    (args.out/'results.json').write_text(json.dumps(results,indent=2,allow_nan=False)+'\n')


if __name__=='__main__':
    main()
