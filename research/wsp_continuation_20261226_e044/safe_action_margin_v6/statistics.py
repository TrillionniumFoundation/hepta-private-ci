"""Paired whole-world bootstrap; each draw recomputes the full mixture CVaR."""
from fractions import Fraction as F
import io
import math
import time
import numpy as np
from scipy.sparse import csr_matrix
import aggregate_test
import research_io as iohelper

METRICS=('mean','cvar','calls','J')


def distribution_arrays(rows,law,label):
    pmfs=[iohelper.pmf_load(row['laws'][law][label]) for row in rows]
    rewards=sorted({r for d in pmfs for r in d['payoff']})
    index={r:i for i,r in enumerate(rewards)}
    row_index=[];columns=[];probabilities=[]
    for i,d in enumerate(pmfs):
        for reward,p in d['payoff'].items():
            row_index.append(i);columns.append(index[reward]);probabilities.append(float(p))
    matrix=csr_matrix((probabilities,(row_index,columns)),shape=(len(pmfs),len(rewards)))
    assert all(F(1)<=d['calls']<=F(7) for d in pmfs)
    mean=np.asarray([float(sum((r*p for r,p in d['payoff'].items()),F(0))) for d in pmfs])
    calls=np.asarray([float(d['calls']) for d in pmfs])
    assert np.all(mean>=-3) and np.all(mean<=1) and np.all(calls>=1) and np.all(calls<=7)
    return matrix,np.asarray(list(map(float,rewards))),mean,calls


def bootstrap_draws(rows,law,label,weights,batch):
    matrix,rewards,means,calls=distribution_arrays(rows,law,label)
    answer=np.empty((len(weights),4))
    for start in range(0,len(weights),batch):
        w=weights[start:start+batch]
        probabilities=np.asarray(matrix.T@w.T).T
        assert np.all(probabilities>=0)
        previous=np.cumsum(probabilities,axis=1)-probabilities
        take=np.minimum(probabilities,np.maximum(0,0.05-previous))
        risk=np.sum(-rewards[None,:]*take,axis=1)/0.05
        mean=w@means;count=w@calls
        answer[start:start+len(w)]=np.c_[mean,risk,count,mean-risk/4-count/100]
    assert np.all(np.isfinite(answer))
    return answer


def hoeffding_radius(width,worlds,coordinates):
    """Conservative rational upper radius; no unbounded real-log rounding claim."""
    threshold=F(2*coordinates,1)/F(1,20)
    exponent=1
    while True:
        term=F(1);lower_exp=term
        for order in range(1,65):
            term*=F(exponent,order);lower_exp+=term
        if lower_exp>=threshold:break
        exponent+=1
    # exp(exponent)>=this positive Taylor partial sum>=threshold, hence
    # log(threshold)<=exponent. Round sqrt(width²*exponent/(2n)) upward.
    radicand=F(width*width*exponent,2*worlds);scale=1<<64
    numerator=radicand.numerator*scale*scale;denominator=radicand.denominator
    upper_integer=(numerator+denominator-1)//denominator
    root=math.isqrt(upper_integer)
    if root*root<upper_integer:root+=1
    radius=F(root,scale)
    assert radius*radius>=radicand
    return radius,{'log_upper_integer':exponent,'exp_lower_partial_sum':str(lower_exp),
                   'required_exp_threshold':str(threshold),'radius_exact':str(radius)}


def main(root,expected_aggregate):
    start=time.monotonic();cpu=time.process_time();p,_,_=iohelper.checked(root,allow_full=True)
    raw=(root/'GLOBAL_TEST_ENCLOSURE.json').read_bytes();assert iohelper.pin(raw)==expected_aggregate
    aggregate=iohelper.load(root/'GLOBAL_TEST_ENCLOSURE.json')
    _,labels,rows,receipts=aggregate_test.read_outcomes(root,aggregate['block_identities'])
    n=len(rows);assert n==p['test_worlds']
    spec=p['statistics'];replicates=spec['bootstrap_replicates']
    weights=np.random.default_rng(spec['bootstrap_seed']).multinomial(n,np.full(n,1/n),size=replicates).astype(float)/n
    mat=iohelper.load(root/'FULL_MATERIALIZATION.json')
    checkpoint_ids={label:mat['full_checkpoints'][label]['identity']['sha256'] for label in labels}
    results={};saved={};planned_hoeffding_coordinates=4*len(spec['contrasts'])
    for law in ('learned','independent'):
        draws={};cache={}
        for label in labels:
            ident=checkpoint_ids[label]
            if ident not in cache:cache[ident]=bootstrap_draws(rows,law,label,weights,spec['bootstrap_batch'])
            draws[label]=cache[ident]
            saved[law+'__'+label]=draws[label]
        group={}
        for left,right in spec['contrasts']:
            key=left+'__minus__'+right
            if left not in draws or right not in draws:
                group[key]={'available':False};continue
            delta=draws[left]-draws[right]
            percentiles=np.quantile(delta,[.025,.975],axis=0,method='linear')
            same_checkpoint=checkpoint_ids[left]==checkpoint_ids[right]
            if same_checkpoint:assert np.all(delta==0)
            bounded={};bound_evidence={}
            for metric,width in [('mean',8),('calls',12)]:
                point=aggregate['contrasts'][law][key][metric]
                lo,hi=F(point['lo']),F(point['hi'])
                radius,evidence=hoeffding_radius(width,n,planned_hoeffding_coordinates)
                bounded[metric]={'lo':'0','hi':'0'} if same_checkpoint else {'lo':str(lo-radius),'hi':str(hi+radius)}
                bound_evidence[metric]=evidence
            group[key]={'available':True,'percentile95':{name:percentiles[:,i].tolist() for i,name in enumerate(METRICS)},
                'paired_mean_calls_simultaneous_Hoeffding':bounded,
                'Hoeffding_outward_evidence':bound_evidence,
                'same_complete_checkpoint':same_checkpoint,
                'same_observed_conditional_distributions':aggregate['contrasts'][law][key]['all_paired_conditional_PMFS_identical'],
                'scope':'bootstrap conditions on fitted/selected models; pointwise approximate, not simultaneous J confirmation'}
        results[law]=group
    memory=io.BytesIO();np.savez_compressed(memory,**saved);payload=memory.getvalue()
    assert len(payload)<=p['caps']['file_bytes']
    with (root/'BOOTSTRAP_DRAWS.private.npz').open('xb') as stream:stream.write(payload)
    result={'schema':'hepta-safe-margin-paired-statistics-v6','worlds':n,'replicates':replicates,
        'seed':spec['bootstrap_seed'],'primary':spec['primary'],'results':results,
        'global_enclosure':expected_aggregate,'draws':iohelper.pin(payload),
        'whole_world_pairing':True,'same_resample_counts_all_arms_and_laws':True,
        'CVaR_reoptimized_on_each_resampled_mixture':True,
        'Hoeffding_family_coordinates':planned_hoeffding_coordinates,'Hoeffding_family_error':.05,
        'bootstrap_arithmetic':'float64, complete conditional PMFs; exact point enclosed separately',
        'bootstrap_scope':'pointwise approximate percentile; no simultaneous multi-arm/J coverage or training-randomness claim',
        'zero_interval_interpretation':'same checkpoint proves identity; merely same observed outcomes does not prove population equivalence',
        'runtime':iohelper.runtime(),'source_manifest':p['sources'],**iohelper.timing(start,cpu)}
    iohelper.save(root/'STATISTICS.json',result)
    return result
