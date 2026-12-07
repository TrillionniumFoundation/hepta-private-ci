"""Exposed-data memory retention and local finite-horizon sensitivity audit."""
import argparse
import json
from pathlib import Path
import time

import numpy as np

from recurrent_trace import forward
from verify_trace import assets
from directional_head import predict
from operators import reference
from probe_mesh import promoted_model
from robust_head import views
from study_v2 import ARMS, HERE, encode, one_thread, sha, write

PROFILES = ('legacy32', 'legacy_native_x2', 'half_euler_native')
GAPS = (0, 10, 20, 40)


def counterfactuals(original, gap):
    a = original[:,0,0].astype(float)
    b = original[np.arange(len(original)), np.argmax(original[:,:,3], axis=1),2].astype(float)
    x = np.concatenate((original[:,:30], np.zeros((len(original),gap,5)), original[:,30:]), axis=1)
    left, right = x.copy(), x.copy()
    left[:,30+gap:,4], right[:,30+gap:,4] = -1., 1.
    return np.concatenate((left,right)), np.r_[a,b], a, b


def restricted_norm(jacobian, populations, states):
    """Exact induced L1 norm on the blockwise zero-mass tangent subspace."""
    result = 0.
    for pop in range(populations):
        block = jacobian[:,pop*states:(pop+1)*states]
        for i in range(states):
            result = max(result, float(abs(block-block[:,i,None]).sum(axis=0).max()/2))
    return result


def feedback_bound(model, recurrent, steps):
    if model.arm == 'tanh':
        return {'probability_generator_bound_applicable':False}
    hnorm = float(abs(model.features).sum(axis=1).max())
    rnorm = float(abs(recurrent).sum(axis=0).max())
    gain = 2*reference.DIFFUSION/(float(model.geo['dx'])*reference.TOP)*hnorm*rnorm
    step = 1+model.dt*gain*(1+.5*model.dt*gain)
    return {'probability_generator_bound_applicable':True,
        'G':gain, 'one_step_upper':step, 'finite_horizon_upper':float(step**steps),
        'scope':'ideal finite map on per-population probability states; FP evaluation is not interval arithmetic'}


def run(output, head_path):
    one_thread()
    output.mkdir(parents=True, exist_ok=False)
    began = time.perf_counter()
    params,tables,manifest = assets(860201)
    heads = np.load(head_path, allow_pickle=False)
    signal = views(880003,128)['id'][0].astype(float)
    protocol = {'scope':'development only; exposed validation population; no R update or head fit',
        'model_seed':860201, 'population':880003, 'latent_count':128,
        'profiles':PROFILES, 'arms':ARMS, 'extra_gap_steps':GAPS, 'dt':.025,
        'counterfactual_queries':[-1,1], 'sensitivity_indices':[0,17],
        'sensitivity_gaps':[0,20,40], 'jacobian_scope':'local derivative at the recorded prefix state, not global contraction',
        'confirmation_accessed':False, 'head_sha256':sha(head_path),
        'frozen_protocol_sha256':sha(HERE/'fresh_v2/PROTOCOL.json'),
        'source_sha256':{p.name:sha(p) for p in (Path(__file__),Path(__file__).with_name('recurrent_trace.py'),Path(__file__).with_name('verify_trace.py'))}}
    write(output/'START.json',protocol)
    rows, predictions, sensitivity, jacobians = [], {}, [], {}
    encoder_calls = 0
    for profile in PROFILES:
        for arm in ARMS:
            prefix = f'{profile}__{arm}__'
            weights,center,scale = (heads[prefix+k] for k in ('stable','center','scale'))
            for gap in GAPS:
                x,target,a,b = counterfactuals(signal,gap)
                features,metrics = encode(profile,arm,.025,params,x,tables,manifest)
                encoder_calls += 1
                value = predict(features,weights,center,scale)
                left,right = np.split(value,2)
                common, interaction = (a+b)/2, (b-a)/2
                common_pred, interaction_pred = (left+right)/2, (right-left)/2
                rows.append({'profile':profile,'arm':arm,'extra_delay_seconds':gap*.025,
                    'mse':float(np.mean((value-target)**2)), 'zero_mse':float(np.mean(target**2)),
                    'prediction_target_variance_ratio':float(np.var(value)/np.var(target)),
                    'common_gain':float(common_pred@common/(common@common)),
                    'query_interaction_gain':float(interaction_pred@interaction/(interaction@interaction)),
                    'query_interaction_mse':float(np.mean((interaction_pred-interaction)**2)),
                    'encoder_seconds':metrics['encoder_seconds']})
                predictions[f'{profile}__{arm}__gap{gap}'] = value
            print(json.dumps({'profile':profile,'arm':arm,'completed_memory_encoders':encoder_calls}),flush=True)
    # Full tangent basis, not a sample of random directions. Still local in state.
    for arm in ARMS:
        model = promoted_model(arm,.025,tables,manifest)
        prefix = f'half_euler_native__{arm}__'
        raw = heads[prefix+'stable'][:-1]/heads[prefix+'scale']
        readout = (raw.reshape(8,3) @ model.features.T).reshape(-1)
        for index in (0,17):
            before = forward(model,params,signal[index:index+1,:30],dtheta=0.)['state']
            d = before.size
            states = before.shape[-1]
            basis = np.eye(d).reshape(d,8,states)
            for gap in (0,20,40):
                tail = np.concatenate((np.zeros((1,gap,5)),signal[index:index+1,30:]),axis=1)
                result = forward(model,params,np.repeat(tail,d,axis=0),
                    state=np.repeat(before,d,axis=0),eligibility=basis,dtheta=0.)
                matrix = result['eligibility'].reshape(d,d).T
                output_gradient = readout @ matrix
                if arm == 'tanh':
                    state_gain = float(abs(matrix).sum(axis=0).max())
                    output_gain = float(abs(output_gradient).max())
                else:
                    state_gain = restricted_norm(matrix,8,states)
                    grouped = output_gradient.reshape(8,states)
                    output_gain = float((grouped.max(axis=1)-grouped.min(axis=1)).max()/2)
                bounds = feedback_bound(model,params['recurrent'],len(tail[0]))
                if bounds.get('finite_horizon_upper',np.inf)+1e-10 < state_gain:
                    raise AssertionError('local tangent exceeds the declared analytic upper bound')
                key=f'{arm}__index{index}__gap{gap}'
                jacobians[key] = matrix
                sensitivity.append({'arm':arm,'index':index,'extra_delay_seconds':gap*.025,
                    'horizon_steps':len(tail[0]), 'state_induced_l1':state_gain,
                    'readout_induced_abs_per_state_l1':output_gain, **bounds})
        print(json.dumps({'arm':arm,'completed_local_jacobians':len(sensitivity)}),flush=True)
    np.savez_compressed(output/'predictions.npz',**predictions)
    np.savez_compressed(output/'jacobians.npz',**jacobians)
    write(output/'RESULTS.json',{'protocol':protocol,'memory':rows,'local_sensitivity':sensitivity,
        'memory_encoder_calls':encoder_calls,'full_state_jacobians':len(sensitivity),
        'seconds':time.perf_counter()-began,'scientific_qualification_claimed':False})
    write(output/'MANIFEST.json',{p.name:sha(p) for p in sorted(output.iterdir()) if p.is_file()})


if __name__ == '__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--output',required=True,type=Path)
    parser.add_argument('--heads',required=True,type=Path)
    args=parser.parse_args()
    run(args.output,args.heads)
