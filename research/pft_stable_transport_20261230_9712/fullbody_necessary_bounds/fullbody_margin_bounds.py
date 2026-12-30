"""Exact necessary full-body edit radii on one fixed captured-feature pair.

No candidate fitting, native replay, encoder forward, or protocol mutation.
"""
import argparse
from fractions import Fraction as F
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import resource
import time
import numpy as np

INPUT_SHA='e50855d23abb9c3e69af82bada9d10b4a902abe808794efdd8e2ad1f82a73592'
HELPER_SHA='68b6d5e3aabb6a446dfbd5adad132055331586df2c176f4e53cde4563f6a7dd6'


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def exact(x):
    return x if isinstance(x,F) else F.from_float(float(x))


def record(x):
    return {'n':str(x.numerator),'d':str(x.denominator)}


def display(x,upper=False):
    out=float(x)
    while (exact(out)<x if upper else exact(out)>x):
        out=math.nextafter(out,math.inf if upper else -math.inf)
    return out


def encode(values):
    values=[exact(x) for x in values]
    exponent=max(x.denominator.bit_length()-1 for x in values)
    if any(x.denominator!=(1<<(x.denominator.bit_length()-1)) for x in values):
        raise ValueError('Non-dyadic coefficient')
    return [x.numerator << (exponent-(x.denominator.bit_length()-1)) for x in values],exponent


def integer_dot(a,b,exponent):
    return F(sum(x*y for x,y in zip(a,b,strict=True)),1<<exponent)


def logarithm_ratio_bounds(x,terms=160):
    lower=2*sum((x**(2*n+1)/(2*n+1) for n in range(terms)),F(0))
    return lower,lower+2*x**(2*terms+1)/((2*terms+1)*(1-x*x))


def main():
    started=time.perf_counter()
    parser=argparse.ArgumentParser()
    parser.add_argument('--input',default='/tmp/hepta_pft_stable_9712/gelu_inputs/LAYA_GELU_INPUTS.private.npz')
    parser.add_argument('--helper',default=str(Path(__file__).with_name('rational_gelu_intervals.py')))
    parser.add_argument('--private-dir',default='/tmp/hepta_pft_stable_9712/fullbody_bounds.private')
    parser.add_argument('--maximum-seconds',type=float,default=180.)
    args=parser.parse_args()
    if sha(args.input)!=INPUT_SHA or sha(args.helper)!=HELPER_SHA:
        raise ValueError('Frozen input or helper mismatch')
    module=importlib.util.spec_from_file_location('fullbody_rational_gelu',args.helper)
    ri=importlib.util.module_from_spec(module);module.loader.exec_module(ri)
    with np.load(args.input,allow_pickle=False) as data:
        names=['h1','base_w1','base_b1','a1','b1','base_w3','a3','b3','target_slots']
        inputs={name:data[name].copy() for name in names}
    for name in names[:-1]:
        if not np.isfinite(inputs[name]).all() or not np.array_equal(inputs[name],inputs[name].astype(np.float32).astype(np.float64)):
            raise ValueError('Stored F32 identity or finiteness failed: '+name)
    if inputs['h1'].shape!=(6,7,768):raise ValueError('Captured shape changed')
    features=[[exact(x) for x in row] for row in inputs['h1'].reshape(42,768)]
    pairs=[]
    for group,target in enumerate(inputs['target_slots']):
        for competitor in range(7):
            if competitor==target:continue
            i,j=7*group+int(target),7*group+competitor
            squared=sum(((a-b)**2 for a,b in zip(features[i],features[j],strict=True)),F(0))
            pairs.append((squared,group,int(target),competitor,i,j))
    pair=min(pairs)
    dh2,group,target,competitor,i,j=pair
    if dh2<=0:raise ValueError('Identical target/competitor features imply positive margin impossible')
    hi,hj=features[i],features[j]
    hi_int,hi_exp=encode(hi);hj_int,hj_exp=encode(hj)
    hi2,hj2=sum((x*x for x in hi),F(0)),sum((x*x for x in hj),F(0))
    b1=[[exact(x) for x in row] for row in inputs['b1']]
    a1=[[exact(x) for x in row] for row in inputs['a1']]
    b3=exact(inputs['b3'][0,0])
    head=[exact(x)+b3*exact(a) for x,a in zip(inputs['base_w3'],inputs['a3'][0],strict=True)]
    w2=sum((x*x for x in head),F(0))
    frobenius2,wdh2=F(0),F(0)
    baseline=(F(0),F(0));channels=[]
    for row in range(768):
        if time.perf_counter()-started>args.maximum_seconds:
            raise TimeoutError('Fixed mathematical-bound calculation time budget exceeded')
        coefficients=[exact(x) for x in inputs['base_w1'][row]]
        if row<4:
            coefficients=[x+sum((b1[row][k]*a1[k][column] for k in range(2)),F(0))
                          for column,x in enumerate(coefficients)]
        integers,exponent=encode(coefficients)
        frobenius2+=F(sum(x*x for x in integers),1<<(2*exponent))
        zi=integer_dot(integers,hi_int,exponent+hi_exp)+exact(inputs['base_b1'][row])
        zj=integer_dot(integers,hj_int,exponent+hj_exp)+exact(inputs['base_b1'][row])
        wdh2+=(zi-zj)**2
        gi,gj=ri.gelu_bounds(zi),ri.gelu_bounds(zj)
        term=ri.outward_bounds(ri.scale_bounds(head[row],(gi[0]-gj[1],gi[1]-gj[0])))
        baseline=ri.add_bounds(baseline,term)
        channels.append({'z_target':record(zi),'z_competitor':record(zj),
                         'score_difference_interval':[record(x) for x in term]})
        if row%128==127:print(json.dumps({'exact_channels_completed':row+1}),flush=True)
    lower_sqrt2,upper_sqrt2=ri.sqrt_bounds(F(2),bits=80)
    derivative=ri.gelu_derivative_bounds(lower_sqrt2)
    lipschitz_upper=derivative[1]+upper_sqrt2-lower_sqrt2
    L=F(113,100)
    if not lipschitz_upper<L:raise ArithmeticError('Chosen global GELU slope constant was not verified')
    norm_bounds={name:ri.sqrt_bounds(value) for name,value in
                 [('head',w2),('body_frobenius',frobenius2),('feature_difference',dh2),
                  ('body_feature_difference',wdh2),('target_feature',hi2),('competitor_feature',hj2)]}
    w=norm_bounds['head'][1];M=norm_bounds['body_frobenius'][1]
    dh=norm_bounds['feature_difference'][1];v=norm_bounds['body_feature_difference'][1]
    beta=min(norm_bounds['target_feature'][1],norm_bounds['competitor_feature'][1])
    log2=logarithm_ratio_bounds(F(1,3));log3=logarithm_ratio_bounds(F(1,2))
    margins={'log9':ri.scale_bounds(2,log3),'log54':ri.add_bounds(log2,ri.scale_bounds(3,log3))}
    radii={};private_radii={}
    for name,margin in margins.items():
        m=margin[0]
        absolute_global=max(F(0),m/(L*w*dh)-M)
        absolute_direction=max(F(0),(m/(L*w)-v)/dh)
        gain=max(F(0),m-baseline[1])
        a=w*beta*dh/2
        b_global=w*dh*(L+beta*M);b_direction=w*(L*dh+beta*v)
        def root_lower(b):
            if not gain:return F(0)
            if not a:return gain/b
            discriminant_upper=ri.sqrt_bounds(b*b+4*a*gain)[1]
            result=2*gain/(b+discriminant_upper)
            if a*result*result+b*result>gain:raise ArithmeticError('Quadratic lower bound rounded inward')
            return result
        values={'absolute_frobenius_lower':absolute_global,'absolute_direction_lower':absolute_direction,
                'contrast_frobenius_lower':root_lower(b_global),'contrast_direction_lower':root_lower(b_direction)}
        radii[name]={key:display(value) for key,value in values.items()}
        radii[name]['strongest_listed_lower']=display(max(values.values()))
        radii[name]['strongest_relative_to_original_fullbody_lower']=display(max(values.values())/M)
        private_radii[name]={'margin_interval':[record(x) for x in margin],
            'gain_lower':record(gain),'quadratic_a_upper':record(a),
            'quadratic_b_global_upper':record(b_global),'quadratic_b_direction_upper':record(b_direction),
            'radii':{key:record(value) for key,value in values.items()}}
    directory=Path(args.private_dir);directory.mkdir(parents=True,exist_ok=True)
    private_path=directory/'fullbody_margin_bounds.private.json'
    private={'schema':'hepta.fullbody_margin.private.v1','input_sha256':INPUT_SHA,
        'selected_pair':{'group':group,'target':target,'competitor':competitor},
        'all_pair_feature_distance_squared':[record(x[0]) for x in pairs],
        'norm_squared':{name:record(value) for name,value in [('head',w2),('body_frobenius',frobenius2),
            ('feature_difference',dh2),('body_feature_difference',wdh2),('target_feature',hi2),('competitor_feature',hj2)]},
        'norm_intervals':{name:[record(x) for x in interval] for name,interval in norm_bounds.items()},
        'baseline_margin_interval':[record(x) for x in baseline],
        'baseline_channels':channels,'gelu_global_slope_upper_proof':record(lipschitz_upper),
        'chosen_slope_upper':record(L),'radii':private_radii}
    with private_path.open('x') as stream:json.dump(private,stream,indent=2);stream.write('\n')
    private_path.chmod(0o600)
    if sha(args.input)!=INPUT_SHA or sha(args.helper)!=HELPER_SHA:raise ValueError('Bound sources changed during execution')
    result={'schema':'hepta.fullbody_margin_bounds.v1','source_sha256':sha(__file__),
        'input_sha256':INPUT_SHA,'helper_sha256':HELPER_SHA,
        'pair_selection':'Minimum exact squared feature distance among the 36 historical target/competitor pairs; lexicographic tie break. No candidate optimization.',
        'examined_pairs':len(pairs),'selected_pair_identifiers_public':False,
        'global_gelu_slope_upper':str(L),'verified_sup_abs_derivative_upper':display(lipschitz_upper,True),
        'norm_intervals':{name:{'lower':display(interval[0]),'upper':display(interval[1],True)} for name,interval in norm_bounds.items()},
        'real_baseline_margin_interval':{'lower':display(baseline[0]),'upper':display(baseline[1],True)},
        'threshold_meaning':{'log9':'Necessary for target probability at least 0.9 against each competitor; not sufficient.',
                            'log54':'Required for the exact 0.9 versus six uniform 0.1/6 probabilities; not necessary for arbitrary 0.9 target probability.'},
        'fullbody_frobenius_necessary_radii':radii,'all_bounds_retained_including_weak_or_zero':True,
        'private_witness':{'file':private_path.name,'sha256':sha(private_path)},
        'scope':'Any full 768x768 body weight edit, fixed exact stored-real head/bias, captured F32 H1 interpreted as real vectors. Not a native-floating guarantee, not a head-edit bound, not a global optimality statement.',
        'native_or_encoder_forwards':0,'new_candidates':0,'protocol_modified':False,
        'mathematical_baseline_interval_evaluations':1536,
        'wall_seconds':time.perf_counter()-started,'peak_rss_kib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}
    output=Path(__file__).with_name('fullbody_margin_bounds_results.json')
    with output.open('x') as stream:json.dump(result,stream,indent=2,allow_nan=False);stream.write('\n')
    print(json.dumps(result,indent=2))


if __name__=='__main__':main()
