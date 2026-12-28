"""Exact rational bounds for arbitrarily long fixed-law Q24 Bayes histories."""
import argparse
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import numpy as np


def digest(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def encode(value):return dict(numerator=str(value.numerator),denominator=str(value.denominator),display=float(value))


def require(condition, message):
    if not condition:
        raise ValueError(message)


def contraction(matrix):
    a,b=matrix[0];c,d=matrix[1]
    big,small=max(a*d,b*c),min(a*d,b*c)
    if small<=0:raise ValueError('strictly positive event weights required')
    scale=1<<40;lo,hi=0,scale-1
    def valid(n):return big*(scale-n)**2<=small*(scale+n)**2
    if not valid(hi):raise ValueError('no contraction bound on the declared rational grid')
    while lo<hi:
        mid=(lo+hi)//2
        if valid(mid):hi=mid
        else:lo=mid+1
    require(valid(lo) and (lo==0 or not valid(lo-1)), 'contraction grid search failed')
    return F(lo,scale)


def derive(bundle,state_weights,output):
    profile=json.loads((bundle/'profile.json').read_text())
    source=json.loads((bundle/'source_bounds.json').read_text())
    binding=json.loads((bundle/'binding.json').read_text())
    require(digest(bundle/'profile.json')==binding['files']['profile.json'], 'profile binding mismatch')
    require(digest(state_weights)==profile['source_state_weights_sha256'], 'state weights mismatch')
    with np.load(state_weights,allow_pickle=False) as archive:
        values=archive['event_weights'].copy()
    require(values.dtype==np.dtype('float64') and values.shape==(2,2,2,2)
            and np.isfinite(values).all() and (values>0).all(), 'invalid event weights')
    require(profile['scale']==1<<24 and type(profile['scale']) is int, 'requires Q24 scale')
    q_array=np.asarray(profile['event_weights_q24'],dtype=object)
    require(q_array.shape==(2,2,2,2), 'invalid quantized weight shape')
    require(all(type(v) is int and 0<v<=profile['scale'] for v in q_array.flat),
            'invalid quantized coefficient')
    matrices=[[[F.from_float(float(v)) for v in row] for row in event]
              for action in values for event in action]
    q=[v for action in profile['event_weights_q24'] for event in action for row in event for v in row]
    exact=[v for matrix in matrices for row in matrix for v in row];scale=profile['scale']
    quantization=max(abs(F(v,scale)-w) for v,w in zip(q,exact))
    joint_error=quantization+F(1,2*scale);eta=min(sum(row) for m in matrices for row in m)
    require(eta>2*joint_error, 'likelihood margin is insufficient')
    epsilon=joint_error/(eta-2*joint_error)+F(1,2*scale)
    require(epsilon==F(source['local_absolute_probability_error_bound_rational']),
            'one-step rational bound mismatch')
    require(quantization==F(source['maximum_weight_error']) and
            joint_error==F(source['joint_probability_error_bound']) and
            eta==F(source['minimum_real_likelihood']), 'source constants mismatch')
    rhos=[contraction(m) for m in matrices];rho=max(rhos)
    lower=min(row[1]/sum(row) for m in matrices for row in m)
    upper=max(row[1]/sum(row) for m in matrices for row in m)
    left,right=lower-epsilon,upper+epsilon
    require(0<left<=right<1 and 0<=rho<1, 'no strict interior contraction domain')
    derivative_floor=min(left*(1-left),right*(1-right))
    logit_step=epsilon/derivative_floor
    probability_bound=logit_step/(4*(1-rho))
    first_lipschitz=max(abs(m[0][0]*m[1][1]-m[0][1]*m[1][0])/
                         min(sum(m[0]),sum(m[1]))**2 for m in matrices)
    initial_logit=(epsilon+first_lipschitz/(2*scale))/derivative_floor
    arbitrary_initial_bound=max(initial_logit,logit_step/(1-rho))/4
    require(probability_bound<1 and arbitrary_initial_bound<1, 'noninformative bound')
    result=dict(schema='hepta.hcsn.all-history-source-bound.v1',
        profile_sha256=digest(bundle/'profile.json'),source_bounds_sha256=digest(bundle/'source_bounds.json'),
        state_weights_sha256=digest(state_weights),proof_program_sha256=digest(__file__),
        single_step_epsilon=encode(epsilon),contraction_upper_bounds=[encode(v) for v in rhos],
        contraction_upper=encode(rho),ideal_output_interval=[encode(lower),encode(upper)],
        quantized_output_interval=[encode(left),encode(right)],logit_derivative_denominator_lower=encode(derivative_floor),
        additive_logit_error=encode(logit_step),uniform_probability_error_shared_q24_initial=encode(probability_bound),
        initial_probability_lipschitz=encode(first_lipschitz),
        uniform_probability_error_nearest_q24_initial=encode(arbitrary_initial_bound),
        finite_history_bound='epsilon_logit*(1-rho**t)/(4*(1-rho)), t>=1, shared Q24 initial state',
        histories='arbitrary length and arbitrary action/observation sequence, compared on the same realized sequence',
        reference='real arithmetic interpretation of the pinned stored FP64 event coefficients',
        arithmetic='exact Fraction comparisons; no floating square-root acceptance',
        scope='source integer semantics; installed all-input Safe Core lowering refinement remains unsupported')
    output.parent.mkdir(parents=True,exist_ok=True)
    output.write_text(json.dumps(result,indent=2)+'\n')
    return result


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('bundle','state-weights','output'):parser.add_argument('--'+name,required=True)
    args=parser.parse_args();result=derive(Path(args.bundle),Path(args.state_weights),Path(args.output))
    print(json.dumps({k:result[k] for k in ('contraction_upper','uniform_probability_error_shared_q24_initial','uniform_probability_error_nearest_q24_initial')}))
