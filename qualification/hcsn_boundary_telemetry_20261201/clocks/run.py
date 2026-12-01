"""Recompute synthetic identifiability and held-donor retrospective estimates."""
import argparse
import gzip
import hashlib
import json
from pathlib import Path
import numpy as np
from clock_inverse import derivative, first_passage, invert_discounts, invert_finite, perpetual_discount

def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def synthetic():
    errors = {'finite_inverse':0., 'discount_inverse':0., 'analytic_jacobian':0.}
    cond = []
    for x in (.35,.75,1.2,2.):
        for w in (-.8,0.,.8):
            pair = [.75,2.]
            probabilities = first_passage(pair,x,w)
            coordinate = invert_finite(pair[0],probabilities[0],pair[1],probabilities[1])
            errors['finite_inverse'] = max(errors['finite_inverse'],*abs(coordinate-[x,w]))
            s1,s2 = .2,2.
            coordinate = invert_discounts(s1,perpetual_discount(s1,x,w),s2,perpetual_discount(s2,x,w))
            errors['discount_inverse'] = max(errors['discount_inverse'],*abs(coordinate-[x,w]))
            J=np.array([derivative(t,x,w) for t in pair])
            h=1e-5
            J0=np.array([(first_passage(pair,x+h,w)-first_passage(pair,x-h,w))/(2*h),
                         (first_passage(pair,x,w+h)-first_passage(pair,x,w-h))/(2*h)]).T
            errors['analytic_jacobian']=max(errors['analytic_jacobian'],float(np.max(abs(J-J0))))
            assert np.linalg.det(J)>0
            cond.append(float(np.linalg.cond(J)))
    assert max(errors.values())<1e-8
    for T in (1.1,1.01,1.001):
        cond.append(dict(second_time=T,jacobian_condition=float(np.linalg.cond([derivative(t,1.,0.) for t in (1.,T)]))))
    W = np.array([[1.05,-.10],[.17,.12],[-.11,.16],[.13,-.10],[.09,.14],[-.06,.11]])
    rng=np.random.default_rng(4512301)
    X=np.column_stack([np.ones(64),rng.uniform(-1.,1.,size=(64,5))])
    test=np.column_stack([np.ones(128),rng.uniform(-1.,1.,size=(128,5))])
    truth=X@W
    exact=np.array([invert_finite(.75,first_passage(.75,x,w),2.,first_passage(2.,x,w)) for x,w in truth])
    exact_W=np.linalg.lstsq(X,exact,rcond=None)[0]
    weight_error=float(np.max(abs(exact_W-W)))
    assert weight_error<1e-9
    rows=[]
    for n in (128,512,2048,8192):
        count=0; empirical=[]; time_cdf=[]
        for x,w in truth:
            if abs(w)>1e-12:
                samples=rng.wald(x/abs(w),x*x,size=n)
                if w>0:
                    samples[rng.random(n)>np.exp(-2*x*w)]=np.inf
            else:
                samples=(x/rng.standard_normal(n))**2
            bins=np.bincount(np.searchsorted([.75,2.],samples,'left'),minlength=3)
            count+=int(any(bins==0))
            empirical.append(np.cumsum(bins+.5)[:2]/(n+1.5))
            time_cdf.append([float(np.mean(np.exp(-s*samples))) for s in (.2,2.)])
        finite=np.array([invert_finite(.75,q1,2.,q2) for q1,q2 in empirical])
        disc=np.array([invert_discounts(.2,q1,2.,q2) for q1,q2 in time_cdf])
        entry=dict(paths_per_input=n,train_keys=64,uncorrected_degenerate_inputs=count)
        for name,estimate in [('finite',finite),('discount',disc)]:
            fit=np.linalg.lstsq(X,estimate,rcond=None)[0]
            pred=test@fit
            xt,wt=(test@W).T
            entry[name]=dict(weight_rmse=float(np.mean((fit-W)**2)**.5),
                held_key_coordinate_rmse=np.mean((pred-test@W)**2,axis=0)**.5,
                held_key_third_clock_cdf_mae=float(np.mean(abs(first_passage(1.3,pred[:,0],pred[:,1])-first_passage(1.3,xt,wt)))))
            entry[name]['held_key_coordinate_rmse']=entry[name]['held_key_coordinate_rmse'].tolist()
        rows.append(entry)
    return dict(max_errors=errors,condition_numbers=cond,exact_affine_weight_max_error=weight_error,sampled_writes=rows)

def records(path):
    obj=json.load(gzip.open(path))
    return {str(d):np.asarray(v['rows']) for d,v in obj.items()}

def bin_counts(rows):
    time=np.where(rows[:,4].astype(bool),rows[:,3],np.inf)
    return np.bincount(np.searchsorted([5.,10.,15.,20.],time,side='left'),minlength=5)

def fit(train):
    pooled=np.concatenate(list(train.values()))
    edges=np.quantile(pooled[:,0],[1/3,2/3])
    fits=[]; arms=['brownian','piecewise_exponential','weibull','four_clock_empirical']
    for group in range(3):
        counts=bin_counts(pooled[np.searchsorted(edges,pooled[:,0])==group])
        early,middle,late=counts[0],sum(counts[1:3]),sum(counts[3:])
        p5,p15=np.cumsum(np.array([early,middle,late])+.5)[:2]/(sum(counts)+1.5)
        x,w=invert_finite(5.,p5,15.,p15)
        times=np.array([5.,10.,15.,20.])
        cumulative=[first_passage(times,x,w)]
        h5,h15=-np.log1p(-np.array([p5,p15]))
        cumulative.append(-np.expm1(-(np.minimum(times,5)*h5/5+np.maximum(times-5,0)*(h15-h5)/10)))
        shape=np.log(h15/h5)/np.log(3.)
        cumulative.append(-np.expm1(-h5*(times/5)**shape))
        cumulative.append(np.cumsum(counts+.5)[:4]/(sum(counts)+2.5))
        fits.append(dict(counts=counts.tolist(),p5=float(p5),p15=float(p15),distance=x,drift=w,
            cdfs={arm:vals.tolist() for arm,vals in zip(arms,cumulative)}))
    return edges,fits,arms

def evaluate(train_path,test_path):
    train,test=records(train_path),records(test_path)
    assert not set(train)&set(test)
    edges,fits,arms=fit(train)
    scores={arm:[] for arm in arms}
    predicted={arm:np.zeros(4) for arm in arms}
    observed=np.zeros(4)
    for donor,rows in sorted(test.items()):
        local={arm:np.zeros(3) for arm in arms}
        for g,fit_ in enumerate(fits):
            sub=rows[np.searchsorted(edges,rows[:,0])==g]
            count=bin_counts(sub)
            observed+=np.cumsum(count)[:4]
            for arm in arms:
                p=np.array(fit_['cdfs'][arm])
                predicted[arm]+=len(sub)*p
                discrete=np.diff(np.r_[0.,p,1.])
                assert np.all(discrete>0)
                indicator=np.arange(5)[:,None]<=np.array([1,3])
                brier=count@(indicator-p[[1,3]])**2
                local[arm]+=np.r_[brier,-count@np.log(discrete)]
        for arm in arms:scores[arm].append((local[arm]/len(rows)).tolist())
    gaps={}
    rng=np.random.default_rng(4512302)
    ids=rng.integers(len(test),size=(10000,len(test)))
    for arm in arms[1:]:
        gap=np.array(scores['brownian'])-scores[arm]
        gaps[arm]=dict(mean=gap.mean(0).tolist(),
            bootstrap_95=np.quantile(gap[ids].mean(1),[.025,.975],axis=0).T.tolist())
    return dict(source_sha256=[digest(train_path),digest(test_path)],donors=[len(train),len(test)],
        windows=[sum(map(len,train.values())),sum(map(len,test.values()))],training_tercile_edges=edges.tolist(),
        training_fits=fits,metrics=['Brier_10','Brier_20','5_category_NLL'],
        means={arm:np.mean(score,axis=0).tolist() for arm,score in scores.items()},
        observed_cumulative=observed.tolist(),expected_cumulative={k:v.tolist() for k,v in predicted.items()},
        paired_brownian_minus_control=gaps,held_donor_ids=sorted(test),held_donor_scores=scores)

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--data',required=True,type=Path,help='coherent-path directory in PR #7750')
    args=p.parse_args()
    result=dict(protocol_sha256=digest(Path(__file__).with_name('PROTOCOL.md')),synthetic=synthetic(),
        allen=evaluate(args.data/'train-paths.json.gz',args.data/'prospective16-paths.json.gz'))
    print(json.dumps(result,indent=2,allow_nan=False))
