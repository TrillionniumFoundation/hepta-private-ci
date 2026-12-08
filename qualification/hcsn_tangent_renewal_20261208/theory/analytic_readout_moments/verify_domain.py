"""Targeted arithmetic-domain repair checks, not a rerun of the scientific grids."""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
import time

import numpy as np

import analytic_moments as current

HERE=Path(__file__).resolve().parent


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    if args.output.exists():raise FileExistsError('Preserve the targeted repair receipt.')
    started=time.process_time()
    spec=importlib.util.spec_from_file_location('analytic_moments_initial_review',HERE/'initial_source/analytic_moments.py')
    initial=importlib.util.module_from_spec(spec);sys.modules[spec.name]=initial;spec.loader.exec_module(initial)
    cases=[
        ('amplitude_coefficient_overflow',ArithmeticError,lambda:current.channels(.5,0.,current.Parameters(reward_amplitude=1e308))),
        ('frequency_square_underflow',ArithmeticError,lambda:current.stationary_moments(0.,current.Parameters(reward_frequency=1e-200))),
        ('discount_diffusion_ratio_overflow',ArithmeticError,lambda:current.Parameters(diffusion=1e-308,discount=1e308).validate()),
        ('level_coefficient_overflow',ArithmeticError,lambda:current.Parameters(discount=.001,reward_frequency=.01,reward_level=1e308).validate()),
        ('nonfinite_parameter',ValueError,lambda:current.Parameters(reward_level=np.nan).validate()),
        ('frequency_outside_family',ValueError,lambda:current.Parameters(reward_frequency=1.).validate()),
        ('zero_diffusion',ValueError,lambda:current.Parameters(diffusion=0.).validate()),
        ('zero_refractory',ValueError,lambda:current.Parameters(refractory=0.).validate()),
        ('lower_boundary_endpoint',ValueError,lambda:current.geometry(-2.,current.Parameters())),
        ('reset_boundary_endpoint',ValueError,lambda:current.geometry(.9,current.Parameters())),
        ('nonfinite_readout_input',ValueError,lambda:current.readouts([1.,np.inf,1.,1.],0.,current.Parameters())),
        ('finite_readout_arithmetic_overflow',ArithmeticError,lambda:current.readouts([1e308,1e308,1e308,1e308],0.,current.Parameters())),
        ('propagation_exponential_overflow',ArithmeticError,lambda:current.propagate_moments(
            [0.,1e308],[0.,0.],[0.,0.],[0.,0.],np.ones(4),current.Parameters())),
        ('nonfinite_phi_function',ArithmeticError,lambda:current.phi_functions(np.asarray([np.inf])))]
    rejections=[]
    for name,kind,operation in cases:
        try:operation()
        except kind as error:
            rejections.append({'case':name,'expected':kind.__name__,'observed':type(error).__name__,'rejected':True})
        else:raise AssertionError('Expected arithmetic/domain rejection did not occur: '+name)
    comparisons=[]
    p,old_p=current.Parameters(),initial.Parameters()
    for b in [-1.,0.,.5]:
        y=np.linspace(b,1.,257)
        new,old=current.channels(y,b,p),initial.channels(y,b,old_p)
        for key in new:
            comparisons.append({'role':'channels/'+str(b)+'/'+key,'bitwise_equal':bool(np.array_equal(new[key],old[key])),
                                'maximum_absolute_difference':float(np.max(np.abs(new[key]-old[key])))})
        new_m,new_rate=current.stationary_moments(b,p)
        old_m,old_rate=initial.stationary_moments(b,old_p)
        comparisons.append({'role':'initial_moments/'+str(b),'bitwise_equal':bool(np.array_equal(new_m,old_m) and new_rate==old_rate),
                            'maximum_absolute_difference':float(np.max(np.abs(new_m-old_m)))})
        times=np.linspace(0.,.02,5);boundaries=np.full_like(times,b);rates=np.full_like(times,new_rate)
        new_tr=current.propagate_moments(times,boundaries,rates,rates,new_m,p)
        old_tr=initial.propagate_moments(times,boundaries,rates,rates,old_m,old_p)
        comparisons.append({'role':'conditional_propagation/'+str(b),'bitwise_equal':bool(np.array_equal(new_tr,old_tr)),
                            'maximum_absolute_difference':float(np.max(np.abs(new_tr-old_tr)))})
        new_r,old_r=current.readouts(new_tr,boundaries,p),initial.readouts(old_tr,boundaries,old_p)
        for key in new_r:
            comparisons.append({'role':'readouts/'+str(b)+'/'+key,'bitwise_equal':bool(np.array_equal(new_r[key],old_r[key])),
                                'maximum_absolute_difference':float(np.max(np.abs(new_r[key]-old_r[key])))})
    result={'scope':'Only previously identified arithmetic-domain rejection and normal-input old/new parity. No BVP, Volterra grid, density grid, cloud job, dataset or model fit rerun.',
        'all_checks_passed':all(x['rejected'] for x in rejections) and all(x['bitwise_equal'] for x in comparisons),
        'rejections':rejections,'normal_input_parity':comparisons,
        'maximum_normal_input_difference':max(x['maximum_absolute_difference'] for x in comparisons),
        'original_scientific_result_unchanged_sha256':sha(HERE/'RESULTS.json'),
        'source_sha256':{n:sha(HERE/n) for n in ['analytic_moments.py','initial_source/analytic_moments.py','verify_domain.py']},
        'process_cpu_seconds_after_imports':time.process_time()-started}
    args.output.write_text(json.dumps(result,indent=2,sort_keys=True,allow_nan=False)+'\n')
    print(json.dumps({'passed':result['all_checks_passed'],'rejection_count':len(rejections),
                      'normal_parity_count':len(comparisons),'maximum_normal_input_difference':result['maximum_normal_input_difference']},indent=2))


if __name__=='__main__':main()
