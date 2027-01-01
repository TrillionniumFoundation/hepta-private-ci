"""Frozen TRAIN-only ball-constrained Belief quadratic: spectral solve vs projected Adam.

This is an adaptation of the least-squares/protection/ridge mechanism, not an
execution of the official WSP4VLA robot pipeline. Only the 49 Belief readout
coordinates can change. No held-out inputs or model forward calls are used.
"""
import argparse
import gzip
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path
import platform
import signal
import struct
import sys
import time
from fractions import Fraction

import numpy as np

sys.dont_write_bytecode = True
RHO = 2.0**-20
STEPS = 1024
LR = 0.01
BETA1, BETA2, EPS = 0.9, 0.999, 1e-8
METHOD_CPU_SECONDS = 120
RADIUS = 1.0-2.0**-40
BISECTION_STEPS = 128
PINS = {
    'archive': (1080062, 'c8a335587e30959f6bd02e75f6bc98d91c7a28500131e03c27b82fd65fed2c65'),
    'parent': (172222, 'da7e77018f55126fe75cb83b1013ac117b444314228438a1e1abde866b620e3d'),
    'rows': (75040, 'c616a4779b2334b133529c3acd64d3d71f86a75a85e72e10c04fea3d7aeabadd'),
    'bank_loader': (9735, '1540ac874ab6f81d1300e6ae6accfd2a8330fad7ea28d8eb77a7cefccd35384b'),
}


def need(condition, reason):
    if not condition:
        raise ValueError(reason)


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False)+'\n').encode()


def save(path, value):
    raw = canonical(value)
    with path.open('xb') as file:
        file.write(raw)
        file.flush()
        os.fsync(file.fileno())
    return pin(raw)


def wordhex(values):
    return np.asarray(values, dtype='<f8').tobytes().hex()


def exact_squared_distance(old, new):
    return sum(((Fraction(float(b))-Fraction(float(a)))**2 for a,b in zip(old,new)), Fraction())


def cpu_timeout(signum, frame):
    raise TimeoutError('METHOD_CPU_TIMER_120_SECONDS')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('archive','parent','rows','bank_loader','out'):
        parser.add_argument('--'+name.replace('_','-'), type=Path, required=True)
    args = parser.parse_args()
    wall0, cpu0 = time.monotonic(), time.process_time()
    args.out.mkdir(parents=True, exist_ok=False)
    inputs = {}
    for name, (size, expected) in PINS.items():
        raw = getattr(args,name).read_bytes()
        need((len(raw),hashlib.sha256(raw).hexdigest()) == (size,expected), 'INPUT_PIN_'+name)
        inputs[name] = pin(raw)
    protocol = {
        'schema':'hepta.wsp.belief49-ball-quadratic-protocol.v1',
        'source':pin(Path(__file__).read_bytes()), 'input_pins':inputs,
        'methods':['direct_ball','projected_adam_1024'],
        'editable_coordinates':49,
        'editable_support':'network.w2[3,0:48] and network.b2[3]; all other values fixed',
        'TRAIN_states':1386,
        'target_rule':'parent action in {4,5} and side differs from exact saved-law p>1/2',
        'target_count':7, 'protection_count':1379,
        'target_value':'log(p)-log1p(-p), p=float(exact saved_law_p); no clipping',
        'objective':'mean_7((H_target delta - target_residual)^2) + mean_1379((H_protect delta)^2) + 2^-20*sum(delta^2)',
        'target_residual':'analytic target logit minus H_target @ original49, using FLOAT64',
        'preservation_coefficient':1.0, 'ridge_coefficient':RHO, 'bias_regularized':True,
        'direct':'eigh of common Gram; delta=V*((V.T@rhs)/(eigenvalues+mu)); fixed 128-step scalar bisection if the unconstrained norm exceeds the common radius',
        'adam':{'steps':STEPS,'learning_rate':LR,'beta1':BETA1,'beta2':BETA2,'epsilon':EPS,
                'initial_delta':'zero','full_batch':True,'gradient':'2*(common_Gram@delta-common_rhs)',
                'selection':'final step only; diagnostic snapshots 32/128/512/1024 never select a candidate'},
        'common_Gram':'same sufficient statistics for both methods; construction and diagnostics charged separately',
        'per_method_CPU_timer_seconds':METHOD_CPU_SECONDS,
        'stored_L2_budget':1.0, 'optimization_ball_radius':RADIUS, 'radius_reserve':2.0**-40,
        'direct_bisection_steps':BISECTION_STEPS, 'Adam_projection':'every step, Euclidean projection onto the same radius ball',
        'prior_unconstrained_comparison_sha256':'4298ce5dc6829adcf83d5d45ba28cde92855c06f9bc74d66fec6e6caa2f2dda6',
        'post_gate':'stored L2<=1 and exact requested actions on all original 1386 cached states; complete-Actor validation is separately required',
        'failed_endpoint':'retain original proposed checkpoint and failure; no rescaling, hyperparameter retry or epoch selection',
        'no_projection_during_optimization':False,
        'equal_budget_scope':'same data, targets, objective, support, L2 admission and CPU ceiling; actual compute differs and is recorded',
        'new_model_forwards':0,'new_training_data':0,'heldout_reads':0,'production_writes':0,
        'paper_scope':'WSP-style quadratic readout adaptation; not official WSP4VLA robot reproduction',
        'paper':'https://arxiv.org/html/2612.41035v1#S3.SS2',
    }
    protocol_pin = save(args.out/'PROTOCOL.public.json', protocol)
    spec = importlib.util.spec_from_file_location('belief49_pinned_bank', args.bank_loader)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    bank, _, archive_pin = module.load(args.archive)
    parent_raw = args.parent.read_bytes()
    parent = json.loads(gzip.decompress(parent_raw))
    records = {r['feature_ref']:r for r in json.loads(gzip.decompress(args.rows.read_bytes()))}
    keys = sorted(bank)
    need(len(records)==len(keys)==1386 and set(keys)==set(records), 'SAME_STATE_IDENTITIES')
    H = np.array([[float(x) for x in bank[k]['h']] for k in keys], dtype=np.float64)
    old = np.asarray(parent['network']['w2'][3]+[parent['network']['b2'][3]], dtype=np.float64)
    need(H.shape==(1386,49) and old.shape==(49,), 'SUPPORT49')
    target_indices, desired_actions = [], []
    target_values = []
    for i, key in enumerate(keys):
        record, saved = records[key], bank[key]
        need(record['parent_action']==saved['original'], 'PARENT_ACTION_BINDING')
        p = Fraction(record['saved_law_p'])
        action = 5 if p>Fraction(1,2) else 4
        change = saved['original'] in (4,5) and action!=saved['original']
        desired_actions.append(action if change else saved['original'])
        if change:
            need(0<p<1, 'FINITE_TARGET_LOGIT')
            target_indices.append(i)
            target_values.append(math.log(float(p))-math.log1p(-float(p)))
    need(len(target_indices)==7, 'EXACTLY_SEVEN_PREDECLARED_TARGETS')
    target_mask = np.zeros(1386, dtype=bool)
    target_mask[target_indices] = True
    X, K = H[target_mask], H[~target_mask]
    target = np.asarray(target_values, dtype=np.float64)
    base = H@old
    residual = target-base[target_mask]
    definitions = {
        'ordered_feature_refs':keys, 'target_feature_refs':[keys[i] for i in target_indices],
        'target_logits_f64_hex':wordhex(target), 'target_residuals_f64_hex':wordhex(residual),
        'parent_readout_f64_hex':wordhex(old), 'desired_actions':desired_actions,
        'H_f64_bytes_sha256':hashlib.sha256(H.astype('<f8').tobytes()).hexdigest(),
        'max_saved_actual_parent_logit_vs_affine_difference':max(abs(float(records[k]['parent_logit'])-base[i]) for i,k in enumerate(keys)),
    }
    definitions_pin = save(args.out/'OBJECTIVE_DEFINITION.private.json', definitions)
    need(definitions_pin=={'bytes':31003,'sha256':'d023df735a70608028944a6a2cce5d6cbc0e6adde7384fec4395bd09e9b6e8ce'}, 'IDENTICAL_TARGET_AND_PROTECTION_DEFINITION')
    common_cpu, common_wall = time.process_time(), time.monotonic()
    G = X.T@X/7 + K.T@K/1379 + RHO*np.eye(49)
    rhs = X.T@residual/7
    need(np.all(np.isfinite(G)) and np.all(np.isfinite(rhs)), 'FINITE_NORMAL_EQUATION')
    eigen = np.linalg.eigvalsh(G)
    need(eigen[0]>0, 'POSITIVE_DEFINITE_RIDGE')
    condition2 = float(np.linalg.cond(G, 2))
    common_cost = {'CPU_seconds':time.process_time()-common_cpu, 'wall_seconds':time.monotonic()-common_wall,
                   'scope':'Gram/rhs assembly and eigvalsh/condition2 diagnostics; shared once'}
    gram_pin = save(args.out/'NORMAL_EQUATION.private.json', {
        'G_49x49_f64le_hex':wordhex(G), 'rhs49_f64le_hex':wordhex(rhs),
        'ridge':RHO, 'condition2':condition2, 'minimum_eigenvalue':float(eigen[0]),'maximum_eigenvalue':float(eigen[-1]),
    })

    need(gram_pin=={'bytes':39387,'sha256':'196f5b7cb05822e37ca186a8a1c82b4dc54805d945a95a5bfe7a7a51a1cbceb9'}, 'IDENTICAL_QUADRATIC_GRAM_AND_RHS')

    def objective(delta):
        a = X@delta-residual
        b = K@delta
        terms = {'target_MSE':float(np.dot(a,a)/7), 'protection_MSE':float(np.dot(b,b)/1379),
                 'ridge_penalty':float(RHO*np.dot(delta,delta))}
        terms['total'] = sum(terms.values())
        return terms

    def actions_for_stored(new):
        changes, target_fail, protected_fail = [], [], []
        for i,key in enumerate(keys):
            z = float(np.dot(new[:48],H[i,:48])+new[48])
            belief = float(1/(1+np.exp(-np.clip(z,-700,700))))
            scores = [float(x) for x in bank[key]['scores']]
            scores[4:6] = [1-2*belief,2*belief-1]
            actual = min(bank[key]['legal'],key=lambda a:(-scores[a],a))
            row = {'feature_ref':key,'parent_action':bank[key]['original'],'desired_action':desired_actions[i],
                   'candidate_action':actual,'candidate_logit':z,'candidate_belief':belief,'target':bool(target_mask[i])}
            if actual!=bank[key]['original']:changes.append(row)
            if actual!=desired_actions[i]:(target_fail if target_mask[i] else protected_fail).append(row)
        return changes,target_fail,protected_fail

    method_results, endpoints = {}, {}
    old_handler = signal.signal(signal.SIGPROF,cpu_timeout)
    for method in protocol['methods']:
        begin_cpu, begin_wall = time.process_time(), time.monotonic()
        delta = np.zeros(49,dtype=np.float64)
        snapshots = []
        completed = 0
        error = None
        multiplier = 0.0
        spectral_iterations = 0
        projection_calls = 0
        projected_steps = 0
        signal.setitimer(signal.ITIMER_PROF,METHOD_CPU_SECONDS)
        try:
            if method=='direct_ball':
                spectral_values, spectral_vectors = np.linalg.eigh(G)
                need(spectral_values[0]>0, 'POSITIVE_SPECTRAL_GRAM')
                coefficients = spectral_vectors.T@rhs
                unconstrained_spectral = coefficients/spectral_values
                if np.linalg.norm(unconstrained_spectral)>RADIUS:
                    lower = 0.0
                    upper = max(1.0,2*float(np.linalg.norm(coefficients))/RADIUS)
                    need(np.linalg.norm(coefficients/(spectral_values+upper))<=RADIUS, 'INITIAL_BISECTION_UPPER_BOUND')
                    for unused in range(BISECTION_STEPS):
                        middle = lower+(upper-lower)/2
                        if np.linalg.norm(coefficients/(spectral_values+middle))>RADIUS:
                            lower=middle
                        else:
                            upper=middle
                        spectral_iterations += 1
                    multiplier=upper
                delta=spectral_vectors@(coefficients/(spectral_values+multiplier))
            else:
                first,second = np.zeros(49),np.zeros(49)
                for step in range(1,STEPS+1):
                    gradient = 2*(G@delta-rhs)
                    first = BETA1*first+(1-BETA1)*gradient
                    second = BETA2*second+(1-BETA2)*(gradient*gradient)
                    unprojected = delta-LR*(first/(1-BETA1**step))/(np.sqrt(second/(1-BETA2**step))+EPS)
                    norm=float(np.linalg.norm(unprojected))
                    projection_calls += 1
                    if norm>RADIUS:
                        delta=unprojected*(RADIUS/norm)
                        projected_steps += 1
                    else:
                        delta=unprojected
                    completed = step
                    need(np.all(np.isfinite(delta)), 'FINITE_ADAM_ENDPOINT')
                    if step in (32,128,512,1024):
                        snapshots.append({'step':step,'objective':objective(delta),'CPU_seconds_including_snapshots':time.process_time()-begin_cpu})
        except TimeoutError as exc:
            error = str(exc)
        finally:
            signal.setitimer(signal.ITIMER_PROF,0)
        core_cost = {'CPU_seconds':time.process_time()-begin_cpu,'wall_seconds':time.monotonic()-begin_wall,
                     'scope':'one spectral factorization plus scalar search, or 1024 Adam updates and ball projections; diagnostic objectives included'}
        post_cpu, post_wall = time.process_time(), time.monotonic()
        need(np.all(np.isfinite(delta)), 'FINITE_ENDPOINT')
        new = old+delta
        stored_delta = new-old
        exact_norm_squared = exact_squared_distance(old,new)
        changed,target_fail,protected_fail = actions_for_stored(new)
        child = json.loads(gzip.decompress(parent_raw))
        child['network']['w2'][3] = new[:48].tolist()
        child['network']['b2'][3] = float(new[48])
        raw = canonical(child)
        packed = gzip.compress(raw,mtime=0)
        filename = method.upper()+'_CANDIDATE.private.json.gz'
        with (args.out/filename).open('xb') as file:
            file.write(packed)
            file.flush()
            os.fsync(file.fileno())
        complete = error is None and (method=='direct_ball' or completed==STEPS)
        admitted = complete and exact_norm_squared<=1 and not target_fail and not protected_fail
        equation_residual = G@stored_delta-rhs
        projected_probe=stored_delta-2*equation_residual
        probe_norm=float(np.linalg.norm(projected_probe))
        if probe_norm>RADIUS:projected_probe*=RADIUS/probe_norm
        projected_gradient_mapping=stored_delta-projected_probe
        stationarity=equation_residual+multiplier*stored_delta
        denom = np.linalg.norm(G,ord=2)*np.linalg.norm(stored_delta)+np.linalg.norm(rhs)
        record = {
            'method':method, 'completed':complete,'failure':error,'gradient_steps':completed,
            'linear_solves':0, 'eigh_calls':int(method=='direct_ball'), 'spectral_bisection_steps':spectral_iterations,
            'projection_calls':projection_calls, 'steps_with_active_projection':projected_steps,
            'optimization_ball_radius':RADIUS, 'requested_delta_L2':float(np.linalg.norm(delta)),
            'direct_KKT_multiplier':multiplier if method=='direct_ball' else None,
            'direct_KKT_stationarity_L2':float(np.linalg.norm(stationarity)) if method=='direct_ball' else None,
            'direct_complementarity_residual':abs(multiplier*(float(np.linalg.norm(stored_delta))-RADIUS)) if method=='direct_ball' else None,
            'projected_gradient_mapping_L2_unit_step':float(np.linalg.norm(projected_gradient_mapping)),
            'requested_delta_objective':objective(delta),'stored_delta_objective':objective(stored_delta),
            'equation_residual_L2':float(np.linalg.norm(equation_residual)),
            'equation_residual_Linf':float(np.linalg.norm(equation_residual,ord=np.inf)),
            'equation_relative_residual':float(np.linalg.norm(equation_residual)/denom) if denom else 0.0,
            'gradient_L2':float(np.linalg.norm(2*equation_residual)),
            'stored_delta_L2':math.sqrt(float(exact_norm_squared)),
            'stored_delta_L1':float(np.abs(stored_delta).sum()),
            'stored_delta_norm_squared_exact':str(exact_norm_squared),
            'changed_F64_words':sum(struct.pack('<d',float(a))!=struct.pack('<d',float(b)) for a,b in zip(old,new)),
            'within_stored_L2_budget':exact_norm_squared<=1,
            'target_actions_fixed':7-len(target_fail),'target_action_failures':len(target_fail),
            'protected_action_failures':len(protected_fail),'cached_changed_state_count':len(changed),
            'post_gate_passed':admitted, 'complete_Actor_validation_required':True,
            'candidate_file':filename,'candidate_checkpoint':pin(packed),'candidate_canonical_json_sha256':hashlib.sha256(raw).hexdigest(),
            'endpoint_selection':'this endpoint only; diagnostics not selected','core_cost':core_cost,'snapshots':snapshots,
        }
        record['private_details'] = save(args.out/(method.upper()+'_DETAILS.private.json'), {
            'old_f64le_hex':wordhex(old),'new_f64le_hex':wordhex(new),'requested_delta_f64le_hex':wordhex(delta),
            'changed_states':changed,'target_failures':target_fail,'protected_failures':protected_fail,
        })
        record['postprocessing_cost'] = {'CPU_seconds':time.process_time()-post_cpu,'wall_seconds':time.monotonic()-post_wall,
                                        'scope':'stored-word materialization, 1386 cached-head action checks, objective/residual/norm diagnostics and private checkpoint output'}
        method_results[method] = record
        endpoints[method] = stored_delta
    signal.signal(signal.SIGPROF,old_handler)
    direct,adam = endpoints['direct_ball'],endpoints['projected_adam_1024']
    for name,expected in inputs.items():
        need(pin(getattr(args,name).read_bytes())==expected,'INPUT_UNCHANGED_'+name)
    differences = adam-direct
    result = {
        'schema':'hepta.wsp.belief49-ball-quadratic-result.v1','completed':True,
        'protocol':protocol_pin,'objective_definition':definitions_pin,'normal_equation':gram_pin,
        'source':pin(Path(__file__).read_bytes()),'input_pins':inputs,
        'normal_matrix':{'shape':[49,49],'condition2':condition2,'minimum_eigenvalue':float(eigen[0]),'maximum_eigenvalue':float(eigen[-1])},
        'baseline_objective':objective(np.zeros(49)),'methods':method_results,
        'Adam_minus_Direct_stored_objective':objective(adam)['total']-objective(direct)['total'],
        'quadratic_distance_identity_term':float(differences@G@differences),
        'normal_equation_cross_term_including_active_multiplier':float(2*differences@(G@direct-rhs)),
        'shared_preprocessing_cost':common_cost,
        'internal_CPU_seconds':time.process_time()-cpu0,'internal_wall_seconds':time.monotonic()-wall0,
        'environment':{'python':platform.python_version(),'numpy':np.__version__,'torch_imported':'torch' in sys.modules},
        'heldout_reads':0,'new_worlds':0,'new_model_forwards':0,'production_writes':0,
        'quality_claim':'surrogate objective and cached-action admission only; full Actor and independent heldout are separate',
    }
    result_pin = save(args.out/'RESULT.public.json',result)
    print(json.dumps({'completed':True,'result':result_pin,'condition2':condition2,
                      'methods':{k:{'objective':v['stored_delta_objective']['total'],'post_gate_passed':v['post_gate_passed'],
                                   'target_actions_fixed':v['target_actions_fixed'],'protected_action_failures':v['protected_action_failures'],
                                   'CPU_seconds':v['core_cost']['CPU_seconds']} for k,v in method_results.items()}},sort_keys=True),flush=True)


if __name__=='__main__':
    main()
