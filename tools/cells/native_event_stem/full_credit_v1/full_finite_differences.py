"""Frozen coordinate/directional differences of the complete continuous objective."""
import json,time
import numpy as np
from full_contract import *
from full_float_reference import continuous_objective
from full_validation import derivative


def perturb(parameters,case,direction,amount):
    p=np.array(parameters,dtype=np.float64,copy=True)
    state=list(case['state']);rows=[[reset,list(features)] for reset,features in case['rows']]
    kind=direction['kind']
    if kind=='parameter_coordinate':p[direction['parameter_index']]+=amount
    elif kind=='parameter_direction':
        bits=bytes.fromhex(direction['positive_bits_little_endian_hex'])
        for j in range(direction['count']):
            p[direction['start']+j]+=amount*(1 if (bits[j//8]>>(j%8))&1 else -1)/direction['normalization']
    elif kind=='state_coordinate':state[direction['index']]+=amount*Q
    elif kind=='feature_coordinate':rows[direction['event']][1][direction['index']]+=amount*Q
    else:raise ValueError('unknown perturbation kind')
    return p,rows,state


def finite_differences(parameters,design,observations,output):
    path=output/'finite_differences.jsonl';failed=[];count=0;model_calls=0
    cpu=time.process_time_ns();wall=time.perf_counter_ns();max_ratio=0.
    episodes={x['name']:x for x in design['primary_cases']}
    specs=[(name,design['ordinary_directions'],design['ordinary_steps'],FD_FINE_ABS)
           for name in design['ordinary_episodes']]
    specs.append((design['low_rms_episode'],design['low_rms_directions'],design['low_rms_steps'],FD_LOW_RMS_FINE_ABS))
    with path.open('x') as log:
        for name,directions,steps,absolute in specs:
            case=episodes[name];native,real=observations[name]
            for index,direction in enumerate(directions):
                exact=derivative(real,direction);fixed=derivative(native,direction,raw=True)
                for step in steps:
                    points=[perturb(parameters,case,direction,sign*step) for sign in (1,-1)]
                    values=[continuous_objective(p,r,s,case['targets']) for p,r,s in points];model_calls+=2
                    fd=(values[0]-values[1])/(2*step);bound=absolute+FD_FINE_REL*abs(fd)
                    analytic_error=abs(exact-fd);native_error=abs(fixed-fd)
                    finest=step==steps[-1];passed=bool(not finest or (analytic_error<=bound and native_error<=bound))
                    ratio=max(analytic_error,native_error)/bound
                    if finest:max_ratio=max(max_ratio,ratio)
                    row={'case':name,'direction_number':index,'direction':direction,'step':step,
                         'objective_plus':values[0],'objective_minus':values[1],'central_difference':fd,
                         'continuous_derivative':exact,'native_derivative':fixed,
                         'continuous_absolute_error':analytic_error,'native_absolute_error':native_error,
                         'bound':bound,'finest_gate_applied':finest,'acceptance_ratio':ratio,'ok':passed}
                    log.write(json.dumps(row,sort_keys=True)+'\n');count+=1
                    if not passed:failed.append({'case':name,'direction_number':index,'step':step,'ratio':ratio})
    if count!=design['expected_fd_comparisons']:raise AssertionError('frozen finite-difference row count mismatch')
    return {'ok':not failed,'rows':count,'continuous_objective_evaluations':model_calls,
            'maximum_finest_acceptance_ratio':max_ratio,'failed':failed,
            'wall_ns':time.perf_counter_ns()-wall,'cpu_ns':time.process_time_ns()-cpu}
