"""Score one masked interior observation conditional on two observed endpoint vectors."""
import hashlib
import json
from pathlib import Path
import sys
import numpy as np
from scipy.integrate import quad
from scipy.optimize import minimize
from scipy.special import ndtr, expit
from bridge import bridge, marginals


def load(path):
    rows = path.read_text().split('@data')[-1].strip().splitlines()
    values = np.array([[np.fromstring(ch, sep=',') for ch in row.split(':')[:6]]
                       for row in rows])
    if values.shape != (40, 6, 100):
        raise ValueError("Expected the original 40 x 6 x 100 UEA file")
    return values[:,[0,3],:]


def bivariate_cdf(x, y, rho):
    # Plackett's identity starts from the independent normal CDF.
    def density(r):
        return np.exp(-(x*x-2*r*x*y+y*y)/(2*(1-r*r)))/(2*np.pi*np.sqrt(1-r*r))
    return ndtr(x)*ndtr(y)+quad(density,0,rho,epsabs=1e-13)[0]


def examples(data,floor):
    rows = []
    for person, record in enumerate(data):
        for start in range(0,96,16):
            past = record[:,start:start+12]
            delta = np.diff(past,axis=1)
            sd = np.maximum(delta.std(axis=1,ddof=1),floor)
            std = np.maximum(past.std(axis=1,ddof=1),floor)
            z = (past[:,-1]-past.mean(axis=1))/std
            left = np.array([.8,.9])+[.4,.35]*np.tanh(z)
            threshold = past[:,-1]-2*sd*left
            right = (record[:,start+15]-threshold)/(2*sd)
            if min(right) <= 0:
                continue
            rho = .6*np.corrcoef(delta)[0,1] if all(delta.std(axis=1)>0) else 0.
            label = int(np.any(record[:,start+13]<=threshold))
            a,b = left+right
            mid = 1-bivariate_cdf(a,b,rho)
            independent = 1-ndtr(a)*ndtr(b)
            single = marginals(left,right)
            lower,upper = max(0.,sum(single)-1),min(single)
            try:
                surv,_ = bridge(left,right,rho)
                low,high = 1-surv,1-surv
            except (ValueError,ArithmeticError):
                low,high = 1-upper,1-lower
            rows.append(dict(record=person,start=start,left=left.tolist(),right=right.tolist(),
                             rho=float(rho),label=label,mid=float(mid),ind=float(independent),
                             continuous_interval=[float(low),float(high)]))
    return rows


def losses(y,p):
    p=np.clip(p,1e-12,1-1e-12)
    return np.array([(p-y)**2,-np.where(y,np.log(p),np.log1p(-p))]).T


def run(train,test):
    floor = np.max([np.full(2,1e-6),.05*np.median([np.diff(r[:,s:s+12]).std(axis=1,ddof=1)
        for r in train for s in range(0,96,16)],axis=0)],axis=0)
    tr,te=examples(train,floor),examples(test,floor)
    def matrices(rows):
        return (np.array([[*r["left"],*r["right"],r["rho"]] for r in rows]),
                np.array([r["label"] for r in rows]))
    x,y=matrices(tr)
    z,labels=matrices(te)
    mean,scale=x.mean(axis=0),np.maximum(x.std(axis=0),1e-8)
    def design(x):
        return np.c_[np.ones(len(x)),(x-mean)/scale]
    X=design(x)
    def criterion(w):
        margin=X@w
        return (np.sum(np.logaddexp(0,margin)-y*margin)+sum(w[1:]**2)/2,
                X.T@(expit(margin)-y)+np.r_[0,w[1:]])
    fit=minimize(criterion,np.zeros(6),jac=True,method='BFGS')
    if np.max(abs(criterion(fit.x)[1]))>1e-5:
        raise ArithmeticError('Logistic fit failed to converge')
    bounds=np.array([r["continuous_interval"] for r in te])
    per_arm=dict(prevalence=np.full(len(te),np.mean(y)),mid=np.array([r["mid"] for r in te]),
                 independent=np.array([r["ind"] for r in te]),logistic=expit(design(z)@fit.x),
                 continuous_interval_midpoint=bounds.mean(axis=1))
    assert np.min(bounds[:,1]-per_arm['mid']) >= -1e-11
    costs={key:losses(labels,values) for key,values in per_arm.items()}
    recs=np.array([r["record"] for r in te])
    counts=np.bincount(recs,minlength=40)
    boots=np.random.default_rng(18437).integers(0,40,size=(5000,40))
    def compare(name):
        gap=costs['mid'][:,0]-costs[name][:,0]
        total=np.bincount(recs,weights=gap,minlength=40)
        gaps=total[boots].sum(1)/counts[boots].sum(1)
        return [float(np.mean(gap)),*map(float,np.quantile(gaps,[.025,.975]))]
    for row,prob in zip(te,per_arm["logistic"]):
        row["logistic"]=float(prob)
    return dict(n_train=len(y),n_train_positive=int(y.sum()),n_test=len(te),
                n_test_positive=int(labels.sum()),window_floor=floor.tolist(),
                test_positive_records=int(len(set(recs[labels>0]))),
                all_test_records=int(len(set(recs))),beta=fit.x.tolist(),
                continuous_bounds_maxwidth=float(np.max(bounds[:,1]-bounds[:,0])),
                continuous_bounds_used=int(np.sum(bounds[:,1]>bounds[:,0])),
                scores={key:[float(np.mean(per_arm[key])),*map(float,val.mean(axis=0))]
                        for key,val in costs.items()},
                midpoint_minus_other_brier={k:compare(k) for k in costs if k!='mid'},
                rows=te)


if __name__=='__main__':
    train,test=(Path(item) for item in sys.argv[1:])
    results=run(load(train),load(test))
    results["input_sha256"]={p.name:hashlib.sha256(p.read_bytes()).hexdigest()
                             for p in [train,test]}
    print(json.dumps(results,indent=2))
