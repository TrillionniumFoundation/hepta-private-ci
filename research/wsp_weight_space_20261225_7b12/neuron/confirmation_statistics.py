"""Frozen paired stratified uncertainty; numerical and population scopes differ."""
from fractions import Fraction as F
import hashlib,math
import numpy as np
import bootstrap_pmf as old

LAWS=('learned','independent')
BASES=('e6','adam_matched')

def describe(rows):
    result={}
    for law in LAWS:
        arms=list(rows[0]['laws'][law]);result[law]={}
        risks={name:old.exact_tail([{F(x['payoff']):F(x['mass']) for x in row['laws'][law][name]['pmf']} for row in rows],[1]*len(rows)) for name in arms}
        for name in arms:
            values=[row['laws'][law][name] for row in rows]
            item=dict(mean=list(map(str,mean_interval([F(x['value']) for x in values]))),
                calls=list(map(str,mean_interval([F(x['calls']) for x in values]))),
                fees=list(map(str,mean_interval([F(x['fees']) for x in values]))),
                completion=list(map(str,mean_interval([F(x['completion']) for x in values]))),
                pooled_CVaR95=list(map(str,mean_interval([risks[name]]))),comparisons={})
            for base in ('e6','adam_matched','adam_old','r3'):
                old_values=[row['laws'][law][base] for row in rows]
                gains=[F(x['value'])-F(y['value']) for x,y in zip(values,old_values)]
                mean=sum(gains,F(0))/len(gains);risk=risks[name]-risks[base]
                calls=sum((F(x['calls'])-F(y['calls']) for x,y in zip(values,old_values)),F(0))/len(values)
                item['comparisons'][base]=dict(delta_mean=list(map(str,mean_interval([mean]))),
                    delta_pooled_CVaR95=list(map(str,mean_interval([risk]))),delta_calls=list(map(str,mean_interval([calls]))),
                    research_NDU_delta=list(map(str,mean_interval([mean-F(1,4)*risk-F(1,100)*calls]))),
                    positive_roots=sum(x>0 for x in gains),negative_roots=sum(x<0 for x in gains),zero_roots=sum(x==0 for x in gains),
                    worst_root_gain=str(min(gains)),per_world_risk_increases=sum(F(x['cvar95'])>F(y['cvar95']) for x,y in zip(values,old_values)),
                    empirical_hard_budget_pass=mean>0 and risk<=0 and calls<=0)
            item['reachable_negative_advantage_state_count_vs_E6']=sum(x['reachable_negative_advantage_states'] for x in values)
            result[law][name]=item
    return result

def mean_interval(values):
    scale=10**18;n=len(values)
    return [F(sum(x.numerator*scale//x.denominator for x in values),n*scale),
            F(sum(-((-x.numerator*scale)//x.denominator) for x in values),n*scale)]

def prepare(rows):
    arrays=[];labels=[];tails={};means={}
    for law in LAWS:
        for name in ('target012',)+BASES:
            pmfs=[{F(x['payoff']):F(x['mass']) for x in row['laws'][law][name]['pmf']} for row in rows]
            tails[law,name]=old.PooledTail(pmfs)
        for base in BASES:
            for field,label in (('value','mean'),(None,'pooled_CVaR95'),('calls','calls')):
                key=law+'/target012_minus_'+base+'/'+label;labels.append(key)
                if field is None:arrays.append(np.zeros(len(rows)))
                else:
                    exact=[F(row['laws'][law]['target012'][field])-F(row['laws'][law][base][field]) for row in rows]
                    arrays.append(np.asarray([float(x) for x in exact]));means[key]=mean_interval(exact)
    return np.asarray(arrays).T,labels,tails,means

def statistics(counts,arrays,tails):
    result=counts@arrays/counts.sum(axis=1)[:,None]
    for li,law in enumerate(LAWS):
        primary=tails[law,'target012'].evaluate(counts)
        for bi,base in enumerate(BASES):result[:,6*li+3*bi+1]=primary-tails[law,base].evaluate(counts)
    return result

def infer(rows):
    rows=sorted(rows,key=lambda row:(row['split'],row['name']));n=len(rows);per=n//2
    assert n==256 and sum(x['split']=='iid' for x in rows)==128 and sum(x['split']=='ood' for x in rows)==128
    arrays,labels,tails,means=prepare(rows)
    rng=np.random.Generator(np.random.PCG64(202612250901));replicates=20000
    draws=np.empty((replicates,len(labels)));index_hash=hashlib.sha256();first_counts=None
    for start in range(0,replicates,32):
        size=min(32,replicates-start)
        indices=rng.integers(0,per,size=(size,2,per),dtype=np.int32);indices[:,1,:]+=per
        indices=indices.reshape(size,n);index_hash.update(indices.astype('<i4').tobytes())
        counts=np.asarray([np.bincount(row,minlength=n) for row in indices],dtype=np.int32)
        if first_counts is None:first_counts=counts[0].copy()
        draws[start:start+size]=statistics(counts,arrays,tails)
    point=statistics(np.ones((1,n),dtype=np.int32),arrays,tails)[0]
    checks=[]
    for key,tail in tails.items():
        for name,counts in (('point',np.ones(n,dtype=np.int32)),('first_resample',first_counts)):
            exact=old.exact_tail(tail.pmfs,counts);approx=float(tail.evaluate(counts[None,:])[0])
            error=abs(F(approx)-exact);assert error<F(1,10**10)
            checks.append(dict(law=key[0],arm=key[1],case=name,error=float(error)))
    return intervals(draws,point,labels,means,n),dict(seed=202612250901,replicates=replicates,
        index_sha256=index_hash.hexdigest(),index_bytes=replicates*n*4,labels=labels,numerical_tail_checks=checks,
        paired_worlds=True,stratified_domains=True,both_laws_share_indices=True,approximate_bootstrap=True),draws

def intervals(draws,point,labels,means,n):
    family=len(labels)
    assert family==12 and len(draws)==20000
    ranks=exact_mc_ranks()
    result={};scale=10**18
    for column,label in enumerate(labels):
        ordered=np.sort(draws[:,column]);expanded=[float(ordered[ranks['lower_tail'][0]-1]),float(ordered[ranks['upper_tail'][1]-1])]
        if label.endswith('pooled_CVaR95'):
            bound=[-4.,4.];method='deterministic payoff-range bound; no distribution-free tail improvement claim'
        else:
            width=12 if label.endswith('/calls') else 8
            target=(7*scale*scale+2*n-1)//(2*n);integer=math.isqrt(target);integer+=integer*integer<target
            radius=width*F(integer,scale);assert radius*radius>=F(width*width*7,2*n)
            lo,hi=means[label]
            bound=[math.nextafter(float(max(F(-width,2),lo-radius)),-math.inf),math.nextafter(float(min(F(width,2),hi+radius)),math.inf)]
            method='Bonferroni Hoeffding; bounded independent world contributions; log(480)<7; exact sample mean enclosure'
        result[label]=dict(point=float(point[column]),MC_expanded_approximate_interval=expanded,
            bounded_interval=bound,bounded_method=method)
    ndu={}
    for base in BASES:
        ndu[base]={}
        for law in LAWS:
            prefix=law+'/target012_minus_'+base+'/'
            ndu[base][law]={}
            for scope,field in (('approximate_bootstrap','MC_expanded_approximate_interval'),('finite_sample_bounded','bounded_interval')):
                m,r,calls=[result[prefix+name][field] for name in ('mean','pooled_CVaR95','calls')]
                lo=F(m[0])-F(1,4)*F(r[1])-F(1,100)*F(calls[1]);hi=F(m[1])-F(1,4)*F(r[0])-F(1,100)*F(calls[0])
                ndu[base][law][scope]=dict(interval=[math.nextafter(float(lo),-math.inf),math.nextafter(float(hi),math.inf)],
                    gamma='1/4',c='1/100',amortized_edit_cost='0',physical_compute_price='UNKNOWN')
    return dict(family_alpha=.05,scalar_family=family,MC_order_statistic_ranks=ranks,intervals=result,NDU=ndu,
        numerical_enclosures_are_not_population_intervals=True,bootstrap_population_coverage_is_approximate=True,
        no_production_adoption_from_empirical_bootstrap=True)

def exact_mc_ranks():
    """Integer binomial tails, p=1/480; MC failure per end is 1/4800."""
    n=20000;den=pow(480,n);mass=pow(479,n);cumulative=0;lower=upper=None
    brackets={}
    for k in range(512):
        previous=cumulative;cumulative+=mass
        for label,numerator in (('lower',1),('upper',4799)):
            if label not in brackets and cumulative*4800>=numerator*den:
                assert previous*4800<numerator*den
                brackets[label]=dict(index=k,below=True,at_or_above=True)
                if label=='lower':lower=k
                else:upper=k+1
        if upper is not None:break
        mass,remainder=divmod(mass*(n-k),(k+1)*479)
        assert remainder==0
    assert lower is not None and upper is not None and 1<=lower<=upper<=n
    return dict(lower_tail=[lower,upper],upper_tail=[n+1-upper,n+1-lower],
        one_based=True,expected_tail_count='125/3',tail_probability='1/480',
        simultaneous_MC_family_alpha='1/100',endpoint_family=24,
        endpoint_one_sided_alpha='1/4800',arithmetic='exact integer binomial CDF',brackets=brackets)
