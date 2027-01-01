"""Independent readback arithmetic and source review; no CTMC/model rerun."""
from pathlib import Path
from fractions import Fraction as F
import argparse, hashlib, json, time


def q(obj):return F(int(obj['numerator_hex'],16),int(obj['denominator_hex'],16))
def pin(path):b=path.read_bytes();return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}


def main():
    p=argparse.ArgumentParser();p.add_argument('--source-root',required=True);p.add_argument('--output',required=True);a=p.parse_args()
    cpu=time.process_time();root=Path(a.source_root);checks=0
    result=json.loads((root/'run_v1/RESULT.public.json').read_bytes());cases={}
    inputs={'qualify_law_ambiguity.py':pin(root/'qualify_law_ambiguity.py'),'RESULT.public.json':pin(root/'run_v1/RESULT.public.json')}
    for name in ('positive','negative'):
        path=root/'run_v1'/(name+'_RATES_AND_BOUNDS.private.json');inputs[path.name]=pin(path)
        saved=json.loads(path.read_bytes());rows=saved['transition_row_counts'];n=len(rows)
        d=saved['quantization_denominator'];rate=saved['uniformization_rate']
        assert n==33 and d==1<<40 and type(rate) is int and rate>0
        eps=[]
        for i,row in enumerate(rows):
            assert len(row)==n and all(type(v) is int and v>=0 for v in row) and sum(row)==d
            original={j:F(float.fromhex(h)) for j,h in saved['source_offdiagonal_F64_hex'][i]}
            assert i not in original and all(v>0 for v in original.values())
            original[i]=-sum(original.values(),F())
            eps.append(sum((abs(F(rate*row[j],d)-(rate if i==j else 0)-original.get(j,F())) for j in range(n)),F()))
            checks+=1
        epsilon=max(eps);assert epsilon==q(saved['generator_row_L1_error']);checks+=1
        perturb=q(saved['horizon'])*epsilon;assert perturb==q(saved['semigroup_function_error_bound']);checks+=1
        lower,upper=map(q,saved['quantized_probability_interval'])
        lo,hi=map(q,saved['rate_CTMC_probability_interval'])
        assert lo==max(F(),lower-perturb) and hi==min(F(1),upper+perturb);checks+=1
        assert 0<=q(saved['poisson_tail_upper'])<=1;checks+=1
        for field,value,direction in [('probability_lower',lo,'down'),('probability_upper',hi,'up')]:
            public=result['cases'][name][field];rounded=q(public)
            assert public['display_is_not_an_outward_bound'] is True
            assert public['rounding_denominator']==1<<64 and public['rounding']==direction
            assert (rounded<=value if direction=='down' else rounded>=value);checks+=1
        assert (lo>F(1,2) if name=='positive' else hi<F(1,2));checks+=1
        cases[name]={'row_count':n,'stored_generator_norm_exactly_recomputed':True,
                     'stored_semigroup_padding_direction_correct':True,
                     'stored_outward_rational_endpoints_enclose_internal_interval':True}
    review={'schema':'hepta.independent-stored-ctmc-review.v1','completed':True,
        'reviewed_source':inputs['qualify_law_ambiguity.py'],'inputs':inputs,'readback_checks':checks,'cases':cases,
        'static_findings':{
          'offdiagonal_rates_define_conservative_generator':'Diagonal is rebuilt as the exact negative row sum; the proof concerns this CTMC.',
          'quantized_generator_is_markov':'Nonnegative integer row counts sum to 2^40 and Qhat=rate*(P-I).',
          'duhamel_error':'Both exact-rate semigroups are Markov contractions; event error <= t*max_row_L1(Q-Qhat). No missing amplification factor is required.',
          'directed_state_propagation':'Nonnegative incoming coefficients preserve lower floor and upper ceil enclosures; upper clipping at one is safe for a probability coordinate.',
          'poisson_normalization':'lower numerator/exp_upper and upper numerator/exp_lower are conservative. 1-partial/exp_upper bounds omitted Poisson mass from above.',
          'two_example_hull_scope':'The reported hull encloses only the two examples. It is not an outer interval for the whole admissible parameter domain.',
          'display_scope':'display uses nearest binary64 and is explicitly not an outward endpoint; use exact numerator/denominator or additionally round displayed decimals outward.',
          'scipy_scope':'Observed SciPy inclusion does not constitute a machine-level proof of the original rounded diagonal or expm implementation.'},
        'material_bound_direction_error_found':False,
        'new_Actor_calls':0,'new_CTMC_or_Poisson_propagations':0,'new_parameter_cases':0,'new_worlds':0,
        'CPU_seconds':time.process_time()-cpu}
    out=Path(a.output);out.parent.mkdir(parents=True,exist_ok=True)
    with out.open('x') as f:json.dump(review,f,sort_keys=True,indent=2);f.write('\n')
    print(json.dumps({'completed':True,'checks':checks,'CPU_seconds':review['CPU_seconds'],'output':pin(out)},sort_keys=True))

if __name__=='__main__':main()
