"""Replay fixed saved checkpoints/gradients without any parameter update."""
import os
for _key in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS'):
    os.environ[_key] = '1'
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import platform
import sys
import time
import numpy as np
import scipy
from audit_results import SOURCES, SEEDS, DATA_SHA, read_zip, read_npz, strict_json, sha
HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'fixed_upper_closed_loop_20261222'))
from closed_loop import ClosedLoop

TOLERANCE = 2e-8


def check(label, actual, expected):
    actual, expected = np.asarray(actual), np.asarray(expected)
    if actual.shape != expected.shape or not np.isfinite(actual).all() or not np.isfinite(expected).all():
        raise AssertionError(label+': shape/nonfinite')
    error = float(np.max(np.abs(actual-expected)/(1+np.abs(actual)+np.abs(expected)),initial=0))
    if error > TOLERANCE:
        raise AssertionError(label+': scaled error '+str(error))
    return dict(label=label,maximum_scaled_error=error)


def replay_seed(seed, path, data):
    start = time.perf_counter()
    if not path.exists():
        return dict(seed=seed,status='missing')
    raw = path.read_bytes()
    members = read_zip(raw)
    if set(members) != {'RESULTS.json','TRACE.json','PARAMETERS.npz','OUTPUTS.npz'}:
        return dict(seed=seed,status='not_scientific_four_member_archive',archive_sha256=sha(raw))
    result = strict_json(members['RESULTS.json'])
    trace = strict_json(members['TRACE.json'])
    parameters = read_npz(members['PARAMETERS.npz'])
    outputs = read_npz(members['OUTPUTS.npz'])
    assert result['output_sha256'] == {name:sha(members[name]) for name in ('TRACE.json','PARAMETERS.npz','OUTPUTS.npz')}
    assert result['protocol_sha256'] == SOURCES['fixed_upper_pilot_20261222/PROTOCOL.json']
    if result['status'] != 'completed':
        return dict(seed=seed,status='original_'+result['status'],archive_sha256=sha(raw))
    assert result['seed']==seed and result['source_sha256']==SOURCES
    for key in ('fit_ids','fit_y','development_ids','development_y'):
        assert np.array_equal(outputs[key],data[key]), key
    rng = np.random.Generator(np.random.PCG64(seed+20000))
    expected_batches = {}
    for index in range(60):
        if index % 8 == 0:
            permutation = rng.permutation(128)
        expected_batches[index+1] = permutation[(index % 8)*16:(index % 8+1)*16]
    network = ClosedLoop(input_size=5,bins=16,delay_bins=4,relaxation=5.)
    body_keys = sorted(k[6:] for k in parameters if k.startswith('body0_'))
    body0 = {k:parameters['body0_'+k] for k in body_keys}
    head0 = parameters['head_hcsn_initial']
    mean, scale = parameters['hcsn_mean'],parameters['hcsn_scale']
    checks, work = [], dict(forward_sequences=0,reverse_sequences=0)
    for update in (1,60):
        saved = trace['hcsn_joint_adam']['updates'][update-1]
        assert saved['update']==update and saved['status']=='accepted_fixed_adam_update'
        body = {k:np.asarray(saved['body_before'][k],dtype=float) for k in body_keys}
        head = np.asarray(saved['head_before'],dtype=float)
        indices = np.asarray(saved['fit_indices'],dtype=int)
        assert np.array_equal(indices,expected_batches[update]), 'minibatch identity'
        assert np.array_equal(saved['row_ids'],data['fit_ids'][indices]), 'minibatch row IDs'
        inputs, labels = data['fit_x'][indices],data['fit_y'][indices]
        body_gradient = {k:np.zeros_like(v) for k,v in body.items()}
        head_gradient = np.zeros_like(head)
        losses = []
        for row,target in zip(inputs,labels):
            seq = network.run(row,body)
            z = np.r_[(seq.features[-1].reshape(-1)-mean)/scale,1.]
            logits = z@head
            normalizer = np.logaddexp.reduce(logits)
            probability = np.exp(logits-normalizer)
            losses.append(float(normalizer-logits[target]))
            error = probability-np.eye(10)[target]
            head_gradient += np.multiply.outer(z,error)/len(indices)
            feature_bar = (head[:-1]@error)/(len(indices)*scale)
            seed_bar = np.zeros_like(seq.features)
            seed_bar[-1] = feature_bar.reshape(network.n,2)
            reverse = network.vjp(seq,observations=seed_bar)
            for key in body_gradient:
                body_gradient[key] += reverse['parameters'][key]
            work['forward_sequences'] += 1
            work['reverse_sequences'] += 1
        head_gradient += (head-head0)/128
        for key in body_gradient:
            body_gradient[key] += .1/128*(body[key]-body0[key])
        prefix='update_'+str(update)+'/'
        checks.append(check(prefix+'sample_ce',losses,saved['sample_ce']))
        checks.append(check(prefix+'head_gradient',head_gradient,saved['head_gradient']))
        for key in body_gradient:
            checks.append(check(prefix+key,body_gradient[key],saved['body_gradient'][key]))
        penalty=np.sum((head-head0)**2)/256+.05/128*sum(np.sum((body[k]-body0[k])**2) for k in body)
        checks.append(check(prefix+'objective',np.mean(losses)+penalty,saved['objective']))
    for body_name,prefix in (('body0_','hcsn_initial'),('body_joint_','hcsn_joint')):
        body = {k:parameters[body_name+k] for k in body_keys}
        for split,indices in (('fit',(0,127)),('development',(0,255))):
            for index in indices:
                seq=network.run(data[split+'_x'][index],body)
                feature=seq.features[-1].reshape(-1)
                checks.append(check(prefix+'/'+split+'/'+str(index),feature,outputs[prefix+'_'+split+'_features'][index]))
                work['forward_sequences'] += 1
    return dict(seed=seed,status='passed',archive_sha256=sha(raw),artifact_payload_hashes_verified=True,
        strict_archive_validation=True,minibatch_identities_verified=True,checks=checks,
        maximum_scaled_error=max(row['maximum_scaled_error'] for row in checks),work=work,
        wall_seconds=time.perf_counter()-start)


def run(results):
    start,cpu=time.perf_counter(),time.process_time()
    source={name:sha((HERE.parent/name).read_bytes()) for name in SOURCES}
    assert source==SOURCES
    data_bytes=(HERE/'data/DATA.npz').read_bytes()
    assert sha(data_bytes)==DATA_SHA
    data=read_npz(data_bytes)
    reports=[]
    for seed in SEEDS:
        try:
            reports.append(replay_seed(seed,results/('SEED_'+str(seed)+'.zip'),data))
        except Exception as error:
            reports.append(dict(seed=seed,status='failed',error=dict(type=type(error).__name__,message=str(error))))
        print(json.dumps({key:reports[-1].get(key) for key in ('seed','status','maximum_scaled_error')}),flush=True)
    unchanged=source=={name:sha((HERE.parent/name).read_bytes()) for name in SOURCES}
    return dict(schema='hepta.hcsn.fixed-H.pilot-physics-replay.v1',
        status='passed' if unchanged and all(r['status']=='passed' for r in reports) else 'incomplete_or_failed',
        source_sha256=source,sources_unchanged=unchanged,
        script_sha256=sha(Path(__file__).read_bytes()),auditor_sha256=sha((HERE/'audit_results.py').read_bytes()),
        data_sha256=DATA_SHA,seeds=reports,
        environment=dict(utc_finished=datetime.now(timezone.utc).isoformat(),python=platform.python_version(),
                         numpy=np.__version__,scipy=scipy.__version__,platform=platform.platform()),
        timing=dict(wall_seconds=time.perf_counter()-start,cpu_seconds=time.process_time()-cpu),
        selection=dict(updates=[1,60],fit_endpoint_rows=[0,127],development_endpoint_rows=[0,255]),
        tolerance_scaled=TOLERANCE,parameter_updates_performed=0,
        scope=['independent CE/logit and gradient aggregation on retained checkpoints',
               'reuses the qualified frozen physics/VJP implementation, not an independent PDE solver',
               'replays two saved minibatches per seed and fixed endpoint feature rows',
               'no optimizer, hyperparameter selection, new training endpoint, or test data',
               'host timing is verification overhead, not a new training-speed measurement'])


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--results',type=Path,default=HERE/'results')
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    if args.output.exists():
        raise FileExistsError('use a fresh replay-report path')
    result=run(args.results)
    with args.output.open('x') as stream:
        json.dump(result,stream,indent=2,allow_nan=False)
        stream.write('\n')
    raise SystemExit(0 if result['status']=='passed' else 1)
