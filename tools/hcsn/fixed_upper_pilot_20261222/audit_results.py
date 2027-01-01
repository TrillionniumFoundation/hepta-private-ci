"""Audit sealed pilot artifacts without fitting or replaying neural physics/BP.

The independent algebra below consumes saved features and gradients. It verifies
their use, not that a saved feature/gradient was produced by the claimed physics.
Five planned seeds remain visible even when absent, failed, or incomplete.
"""
import argparse
from collections import Counter
from datetime import datetime, timezone
import hashlib
import io
import itertools
import json
import math
from pathlib import Path
import zipfile

import numpy as np


HERE = Path(__file__).resolve().parent
COMMIT = "836edf60ca41ba26eee07a67fb123d554d1c5c44"
SEEDS = (11, 29, 47, 71, 101)
SOURCES = {
    "fixed_upper_cost_20261222/fixed_upper.py": "7c8abb00d3866557b075c53c71d35490f0c39e2d1873ba71246d4d9b87749cb3",
    "fixed_upper_cost_20261222/coupled.py": "defd77da6fd2e5b01ec64eae5684bef5dee7fc3f1fb4088d61c0b917ea0339eb",
    "fixed_upper_temporal_20261222/temporal.py": "e38177df93e32522774393d252a81ece313314dda2e6af9e6b72e3a30b9f3e93",
    "fixed_upper_closed_loop_20261222/closed_loop.py": "2de7e5ce765441ba11c8c9ee9a001998c3372f845a854685a529bb99e4dbc2a7",
    "fixed_upper_pilot_20261222/prepare.py": "4d555ab28145e56427cd1e5037e3c6d1182b9b8f6ee8d70e6d466551140c7f0c",
    "fixed_upper_pilot_20261222/readout.py": "23fd628d9e8e73eece05e0e10ce29e973a1609721947f8eb211c200959725410",
    "fixed_upper_pilot_20261222/run_seed.py": "f1f03c31bdde933c3cc2a96889d2cada8ec86134cb1896857efce0798a5dd10e",
    "fixed_upper_pilot_20261222/PROTOCOL.json": "386c2f2fb3e8bf538934b9939c2c7e6c9a1c9435155b739077403ade588cce7f",
}
PROTOCOL_SHA = SOURCES["fixed_upper_pilot_20261222/PROTOCOL.json"]
DATA_SHA = "511c6e1573c8a848ebfcdda27d554e68e157d7a7344fbf02154ab9837f7ec26c"
MANIFEST_SHA = "5df39b22cbfdfd1cdc625d47ca1b542bdf39717770234fb8c19d917bbb8b0737"
BUNDLE_SHA = "4a7dc03328c77ab876882b91ca92df71a5d72823c47c9f558c7c8d503f36c10a"
MEMBERS = {"RESULTS.json", "TRACE.json", "PARAMETERS.npz", "OUTPUTS.npz"}
LIMIT = 16*1024*1024
ATOL, RTOL = 2e-11, 2e-11


def sha(data):
    return hashlib.sha256(data).hexdigest()


def strict_json(data):
    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                raise ValueError("duplicate JSON key: "+key)
            result[key] = value
        return result
    def constant(value):
        raise ValueError("nonfinite JSON constant: "+value)
    def number(value):
        result = float(value)
        if not math.isfinite(result):
            raise ValueError("nonfinite JSON number")
        return result
    return json.loads(data, object_pairs_hook=pairs, parse_constant=constant, parse_float=number)


def read_zip(data, size_limit=LIMIT):
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        entries = archive.infolist()
        if len(entries) > 100 or len({x.filename for x in entries}) != len(entries):
            raise ValueError("duplicate or excessive ZIP entries")
        if any(x.file_size < 0 for x in entries) or sum(x.file_size for x in entries) > size_limit:
            raise ValueError("ZIP uncompressed size exceeds audit bound")
        return {entry.filename: archive.read(entry) for entry in entries}


def read_npz(data):
    members = read_zip(data)
    arrays = {}
    for name, raw in members.items():
        if not name.endswith('.npy') or '/' in name or '\\' in name:
            raise ValueError("unexpected NPZ member")
        stream = io.BytesIO(raw)
        version = np.lib.format.read_magic(stream)
        if version not in ((1, 0), (2, 0)):
            raise ValueError("unsupported NPY version")
        reader = np.lib.format.read_array_header_1_0 if version == (1, 0) else np.lib.format.read_array_header_2_0
        shape, _, dtype = reader(stream)
        count = math.prod(shape)
        if dtype.kind not in 'fiu' or count*dtype.itemsize != len(raw)-stream.tell():
            raise ValueError("NPY numeric payload size/type mismatch")
        value = np.load(io.BytesIO(raw), allow_pickle=False)
        if not np.isfinite(value).all():
            raise ValueError("nonfinite saved array: "+name)
        arrays[name[:-4]] = value
    return arrays


class Audit:
    def __init__(self):
        self.checks, self.errors, self.sections, self.maximum_scaled_error = 0, [], {}, {}

    def require(self, label, condition, detail=None):
        self.checks += 1
        if not condition:
            self.errors.append(dict(check=label, detail=detail))

    def close(self, label, actual, expected, atol=ATOL, rtol=RTOL):
        a, b = np.asarray(actual), np.asarray(expected)
        valid = a.shape == b.shape and np.isfinite(a).all() and np.isfinite(b).all()
        if valid:
            absolute = float(np.max(np.abs(a-b), initial=0))
            scaled = float(np.max(np.abs(a-b)/(1+np.abs(a)+np.abs(b)), initial=0))
            group = label.split('/')[0]
            old = self.maximum_scaled_error.get(group, dict(value=-1))
            if scaled > old['value']:
                self.maximum_scaled_error[group] = dict(value=scaled, check=label, absolute=absolute)
            valid = bool(np.all(np.abs(a-b) <= atol+rtol*np.abs(b)))
            detail = dict(absolute=absolute, scaled=scaled, atol=atol, rtol=rtol)
        else:
            detail = dict(actual_shape=list(a.shape), expected_shape=list(b.shape), finite=False)
        self.require(label, valid, detail)

    def section(self, name, function, *args):
        before = len(self.errors)
        try:
            result = function(self, *args)
        except Exception as error:
            self.errors.append(dict(check=name, exception=type(error).__name__, detail=str(error)))
            result = None
        self.sections[name] = dict(passed=len(self.errors) == before, detail=result)
        return result

    def report(self):
        return dict(passed=not self.errors, checks=self.checks, errors=self.errors,
                    maximum_scaled_error=self.maximum_scaled_error, sections=self.sections)


def metrics(logits, labels):
    if logits.shape != (len(labels), 10) or not np.isfinite(logits).all():
        raise ValueError("classification shape/nonfinite failure")
    normalizer = np.logaddexp.reduce(logits, axis=1)
    losses = normalizer-logits[np.arange(len(labels)), labels]
    correct = int(np.count_nonzero(np.argmax(logits, axis=1) == labels))
    return dict(mean_ce=float(np.mean(losses)), sum_ce=float(np.sum(losses)),
                correct=correct, rows=len(labels), accuracy=correct/len(labels)), np.exp(logits-normalizer[:, None])


def ce_values(design, labels, weights, prior):
    values, p = metrics(design@weights, labels)
    penalty = float(np.sum((weights-prior)**2)/2)
    values.update(prior_penalty=penalty, objective=values['sum_ce']+penalty)
    gradient = design.T@(p-np.eye(10)[labels])+weights-prior
    return values, p, gradient


def check_values(audit, label, saved, computed):
    for key, value in computed.items():
        if key in ('correct', 'rows'):
            audit.require(label+'/'+key, saved.get(key) == value)
        else:
            audit.close(label+'/'+key, saved[key], value)


def design(features, mean, scale):
    if features.shape[1:] != (6,) or mean.shape != (6,) or scale.shape != (6,) or np.any(scale <= 0):
        raise ValueError("invalid saved feature/standardization dimensions")
    return np.column_stack(((features-mean)/scale, np.ones(len(features))))


def initial_parameters(seed):
    small = np.arange(15).reshape(3, 5)
    defaults = dict(E=.3*np.sin(.7+small), U=.5*np.cos(.3+small),
                    V=.04*np.sin(.2+np.arange(9).reshape(3, 3)), bias=np.linspace(-.2, .25, 3),
                    raw_coupling=.7*np.sin(.41+np.arange(27).reshape(3, 3, 3)), xi=np.zeros(3))
    rng = np.random.Generator(np.random.PCG64(seed))
    body = {k: defaults[k]+.15*rng.standard_normal(defaults[k].shape) for k in sorted(defaults)}
    return body, .05*rng.standard_normal((7, 10))


def audit_initial(audit, seed, parameters, outputs, data, complete):
    body0, head0 = initial_parameters(seed)
    expected = {'body0_'+k: v for k, v in body0.items()}
    expected['head_hcsn_initial'] = head0
    expected['reservoir_B'] = np.random.Generator(np.random.PCG64(seed+10000)).standard_normal((6, 5))/math.sqrt(5)
    for key, value in expected.items():
        if key in parameters:
            audit.close('initial/'+key, parameters[key], value, atol=2e-13, rtol=2e-13)
        elif complete:
            audit.require('initial/'+key, False, 'missing parameter')
    for key in ('fit_y', 'fit_ids', 'development_y', 'development_ids'):
        if key in outputs:
            audit.require('data/'+key, np.array_equal(outputs[key], data[key]))
        elif complete:
            audit.require('data/'+key, False, 'missing labels/IDs')
    for prefix, raw_key in (('hcsn', 'hcsn_initial_fit_features'), ('reservoir', 'reservoir_fit_features')):
        if raw_key in outputs:
            raw = outputs[raw_key]
            audit.require('standardization/'+prefix+'_shape', raw.shape == (128, 6))
            audit.close('standardization/'+prefix+'_mean', parameters[prefix+'_mean'], raw.mean(axis=0))
            audit.close('standardization/'+prefix+'_scale', parameters[prefix+'_scale'], np.maximum(raw.std(axis=0), 1e-4))
    return dict(body_parameters=sum(x.size for x in body0.values()), head_parameters=head0.size,
                raw_coupling_default_identity='atanh(tanh(x))=x, checked within 2e-13; no scalar solver called')


def audit_predictions(audit, parameters, outputs, result, data, arms):
    computed, missing = {}, []
    complete = result['status'] == 'completed'
    for arm in arms:
        source = 'reservoir' if arm.startswith('matched_') else ('hcsn_joint' if arm == 'hcsn_joint_adam' else 'hcsn_initial')
        stats = 'reservoir' if source == 'reservoir' else 'hcsn'
        for split in ('fit', 'development'):
            raw_key, head_key = source+'_'+split+'_features', 'head_'+arm
            logit_key = arm+'_'+split+'_logits'
            if raw_key not in outputs or head_key not in parameters:
                missing.append(logit_key)
                audit.require('predictions/available/'+logit_key, not complete and logit_key not in outputs)
                continue
            z = design(outputs[raw_key], parameters[stats+'_mean'], parameters[stats+'_scale'])
            logits = z@parameters[head_key]
            value, _ = metrics(logits, data[split+'_y'])
            computed.setdefault(arm, {})[split] = value
            if logit_key in outputs:
                audit.close('predictions/'+logit_key, outputs[logit_key], logits)
            elif complete:
                audit.require('predictions/'+logit_key, False, 'missing logits')
            stored = result.get('metrics', {}).get(arm, {}).get(split)
            if stored is not None:
                check_values(audit, 'metrics/'+arm+'/'+split, stored, value)
            elif complete:
                audit.require('metrics/'+arm+'/'+split, False, 'missing metrics')
    return dict(recomputed=computed, missing=missing, conditional_on_saved_features=True)


def audit_newton(audit, trace, z, labels, prior, endpoint, settings):
    states, solves, trials = trace.get('states', []), trace.get('solves', []), trace.get('trials', [])
    status = trace.get('status')
    if not states:
        audit.require('newton/empty_status', status in (None, 'failed', 'budget_exhausted'))
        return dict(status=status, states=0, endpoint_available=endpoint is not None)
    by_iteration = {s['iteration']: s for s in solves}
    audit.require('newton/unique_solves', len(by_iteration) == len(solves))
    audit.require('newton/solve_order', [s['iteration'] for s in solves] == sorted(by_iteration))
    expected, accepted_count, ambiguous, residuals = prior.copy(), 0, [], []
    threshold = None
    seen_trials = 0
    final_norm = None
    for index, state in enumerate(states):
        label = 'newton/state_'+str(index)
        audit.require(label+'/iteration', state['iteration'] == index and index <= settings['max_iterations'])
        weights = np.array(state['weights'])
        audit.close(label+'/chain', weights, expected)
        values, p, gradient = ce_values(z, labels, weights, prior)
        check_values(audit, label, state, values)
        norm = float(np.max(np.abs(gradient)))
        final_norm = norm
        audit.close(label+'/gradient', state['gradient'], gradient)
        audit.close(label+'/gradient_inf', state['gradient_inf'], norm)
        if index == 0:
            threshold = settings['stationarity_relative']*(1+norm)
            audit.close('newton/threshold', trace['threshold'], threshold, atol=1e-18, rtol=1e-11)
        local_trials = [t for t in trials if t['iteration'] == index]
        seen_trials += len(local_trials)
        if index not in by_iteration:
            audit.require(label+'/no_orphan_trials', not local_trials)
            audit.require(label+'/terminal_without_solve', index == len(states)-1)
            continue
        audit.require(label+'/nonstationary_solve', state['gradient_inf'] > trace['threshold'] and index < settings['max_iterations'])
        direction = np.array(by_iteration[index]['direction'])
        hessian = np.eye(prior.size)
        for row, probability in zip(z, p):
            hessian += np.kron(np.outer(row, row), np.diag(probability)-np.outer(probability, probability))
        residual = float(np.max(np.abs(hessian@direction.ravel()+gradient.ravel()))/(1+norm))
        residuals.append(residual)
        audit.require(label+'/linear_residual', residual < 1e-10, residual)
        audit.close(label+'/saved_residual', by_iteration[index]['scaled_residual'], residual)
        slope = float(np.sum(gradient*direction))
        audit.require(label+'/descent', slope < 0)
        accepted = False
        for backtrack, trial in enumerate(local_trials):
            tlabel = label+'/trial_'+str(backtrack)
            alpha = settings['shrink']**backtrack
            audit.require(tlabel+'/count', backtrack <= settings['max_backtracks'] and not accepted)
            audit.close(tlabel+'/alpha', trial['alpha'], alpha, atol=0, rtol=0)
            candidate = weights+alpha*direction
            finite = bool(np.isfinite(candidate).all())
            audit.require(tlabel+'/finite', trial['finite'] == finite)
            if not finite:
                audit.require(tlabel+'/failed_nonfinite', trial['weights'] is None and status == 'failed' and not trial['accepted'])
                continue
            audit.close(tlabel+'/weights', trial['weights'], candidate)
            if 'objective' not in trial:
                audit.require(tlabel+'/incomplete', status == 'failed' and backtrack == len(local_trials)-1)
                continue
            value, _, _ = ce_values(z, labels, candidate, prior)
            bound = values['objective']+settings['armijo_c']*alpha*slope
            audit.close(tlabel+'/objective', trial['objective'], value['objective'])
            audit.close(tlabel+'/bound', trial['armijo_bound'], bound)
            audit.require(tlabel+'/recorded_decision', trial['accepted'] == (trial['objective'] <= trial['armijo_bound']))
            margin, tolerance = value['objective']-bound, ATOL+RTOL*abs(bound)
            if abs(margin) <= tolerance:
                ambiguous.append(dict(iteration=index, backtrack=backtrack, margin=margin, tolerance=tolerance))
            else:
                audit.require(tlabel+'/independent_decision', trial['accepted'] == (margin <= 0))
            if trial['accepted']:
                expected, accepted = candidate, True
                accepted_count += 1
        if index < len(states)-1:
            audit.require(label+'/advance_requires_acceptance', accepted)
    audit.require('newton/no_orphan_solves', set(by_iteration).issubset(range(len(states))))
    audit.require('newton/no_orphan_trials', seen_trials == len(trials))
    audit.require('newton/trial_order', [t['iteration'] for t in trials] == sorted(t['iteration'] for t in trials))
    if endpoint is not None:
        audit.close('newton/endpoint', endpoint, expected)
    last = states[-1]
    if status == 'stationary':
        audit.require('newton/stationarity', last['gradient_inf'] <= trace['threshold'] and final_norm <= threshold+ATOL)
        audit.require('newton/terminal_no_solve', last['iteration'] not in by_iteration)
    elif status == 'iteration_limit':
        audit.require('newton/iteration_limit', len(states) == settings['max_iterations']+1 and last['gradient_inf'] > trace['threshold'])
    elif status == 'line_search_failed':
        last_trials = [t for t in trials if t['iteration'] == last['iteration']]
        audit.require('newton/line_search_failed', len(last_trials) == settings['max_backtracks']+1 and not any(t['accepted'] for t in last_trials))
    else:
        audit.require('newton/partial_status', status in ('failed', 'budget_exhausted'))
    if status in ('stationary', 'iteration_limit', 'line_search_failed'):
        audit.require('newton/counts', trace['counts'] == dict(objective=1+len(trials), gradient=len(states),
            hessian=len(solves), spd_solve=len(solves), lstsq=0))
    return dict(status=status, states=len(states), accepted_steps=accepted_count, gradient_inf=final_norm,
                threshold=threshold, maximum_solve_residual=max(residuals, default=0),
                armijo_roundoff_ambiguous=ambiguous, endpoint_available=endpoint is not None)


def audit_ridge(audit, trace, z, labels, prior, endpoint):
    if not trace:
        return dict(status='not_completed')
    weights = np.array(trace['weights'])
    target = np.eye(10)[labels]
    normal = z.T@(z@weights-target)+weights-prior
    residual = float(np.max(np.abs(normal))/(1+np.max(np.abs(z.T@target+prior))))
    audit.require('ridge/status', trace['status'] == 'solved')
    audit.require('ridge/normal_equations', residual < 1e-10, residual)
    audit.close('ridge/recorded_residual', trace['normal_scaled_residual'], residual)
    audit.close('ridge/objective', trace['squared_objective'], np.sum((z@weights-target)**2)+np.sum((weights-prior)**2))
    singular = np.sqrt(np.linalg.eigvalsh(z.T@z+np.eye(7)))[::-1]
    audit.close('ridge/singular_values', trace['singular_values'], singular)
    audit.require('ridge/rank', trace['rank'] == 7)
    audit.require('ridge/counts', trace['counts'] == dict(objective=0, gradient=0, hessian=0, spd_solve=0, lstsq=1))
    if endpoint is not None:
        audit.close('ridge/endpoint', endpoint, weights)
    return dict(status=trace['status'], normal_scaled_residual=residual, endpoint_available=endpoint is not None)


def audit_adam(audit, trace, seed, parameters, data, settings):
    body_keys = sorted(k[len('body0_'):] for k in parameters if k.startswith('body0_'))
    prior = {k: parameters['body0_'+k] for k in body_keys}
    prior['head'] = parameters['head_hcsn_initial']
    current = {k: v.copy() for k, v in prior.items()}
    audit.require('adam/initial_names', set(trace['initial_body']) == set(body_keys))
    for k in body_keys:
        audit.close('adam/initial/'+k, trace['initial_body'][k], prior[k])
    audit.close('adam/initial/head', trace['initial_head'], prior['head'])
    first, second = {k: np.zeros_like(v) for k, v in current.items()}, {k: np.zeros_like(v) for k, v in current.items()}
    rng, accepted = np.random.Generator(np.random.PCG64(seed+20000)), 0
    beta1, beta2 = settings['adam_beta']
    records = trace.get('updates', [])
    audit.require('adam/update_limit', len(records) <= settings['updates'])
    for index, record in enumerate(records):
        step, label = index+1, 'adam/update_'+str(index+1)
        if index % 8 == 0:
            order = rng.permutation(128)
        indices = order[(index % 8)*16:(index % 8+1)*16]
        audit.require(label+'/number', record['update'] == step)
        audit.require(label+'/batch_indices', np.array_equal(record['fit_indices'], indices))
        audit.require(label+'/row_ids', np.array_equal(record['row_ids'], data['fit_ids'][indices]))
        before = {**record['body_before'], 'head': record['head_before']}
        audit.require(label+'/body_names', set(record['body_before']) == set(body_keys))
        for key, value in current.items():
            audit.close(label+'/before/'+key, before[key], value)
        if record['status'] == 'accepted_fixed_adam_update':
            audit.require(label+'/complete_record', all(k in record for k in
                ('sample_ce', 'mean_ce', 'regularization', 'objective', 'body_gradient', 'head_gradient',
                 'gradient_l2', 'clip_factor', 'body_after', 'head_after')))
        if 'mean_ce' in record:
            losses = np.array(record['sample_ce'])
            audit.require(label+'/sample_losses', losses.shape == (16,) and np.isfinite(losses).all() and np.all(losses >= 0))
            penalty = float(np.sum((current['head']-prior['head'])**2)/256
                            +.05/128*sum(np.sum((current[k]-prior[k])**2) for k in body_keys))
            audit.close(label+'/mean_ce', record['mean_ce'], np.mean(losses))
            audit.close(label+'/regularization', record['regularization'], penalty)
            audit.close(label+'/objective', record['objective'], np.mean(losses)+penalty)
        if 'body_gradient' not in record:
            audit.require(label+'/partial_tail', index == len(records)-1 and record['status'] == 'running' and trace['status'] != 'fixed_budget_completed')
            continue
        gradient = {k: np.array(v) for k, v in record['body_gradient'].items()}
        gradient['head'] = np.array(record['head_gradient'])
        audit.require(label+'/gradient_names', set(gradient) == set(prior))
        norm = math.sqrt(sum(float(np.vdot(gradient[k], gradient[k])) for k in current))
        factor = min(1., 5/norm) if norm else 1.
        audit.close(label+'/norm', record['gradient_l2'], norm)
        audit.close(label+'/clip', record['clip_factor'], factor)
        proposed = {}
        for key in current:
            if gradient[key].shape != current[key].shape or not np.isfinite(gradient[key]).all():
                raise ValueError('Adam gradient shape/nonfinite failure: '+key)
            g = factor*gradient[key]
            first[key] = beta1*first[key]+(1-beta1)*g
            second[key] = beta2*second[key]+(1-beta2)*np.square(g)
            rate = settings['head_lr'] if key == 'head' else settings['controller_lr']
            proposed[key] = current[key]-rate*(first[key]/(1-beta1**step))/(np.sqrt(second[key]/(1-beta2**step))+settings['epsilon'])
        if record['status'] == 'accepted_fixed_adam_update':
            after = {**record['body_after'], 'head': record['head_after']}
            audit.require(label+'/after_names', set(record['body_after']) == set(body_keys))
            for key in current:
                audit.close(label+'/after/'+key, after[key], proposed[key])
            current, accepted = proposed, accepted+1
        else:
            audit.require(label+'/unaccepted_tail', index == len(records)-1 and trace['status'] != 'fixed_budget_completed')
    for key in body_keys:
        audit.close('adam/checkpoint/'+key, parameters['body_joint_'+key], current[key])
    audit.close('adam/checkpoint/head', parameters['head_joint_last_retained'], current['head'])
    if trace['status'] == 'fixed_budget_completed':
        audit.require('adam/completed_count', accepted == settings['updates'] == len(records))
        audit.close('adam/endpoint_head', parameters['head_hcsn_joint_adam'], current['head'])
    else:
        audit.require('adam/partial_status', trace['status'] in ('failed', 'budget_exhausted'))
    return dict(status=trace['status'], retained_records=len(records), accepted_updates=accepted,
                derived_first_moments_after_last_gradient={k: v.tolist() for k, v in first.items()},
                derived_second_moments_after_last_gradient={k: v.tolist() for k, v in second.items()},
                gradient_authenticity='not independently recomputed; saved gradients are replay inputs')


def audit_wrapper(audit, members, seed):
    value = strict_json(members['WRAPPER_FAILURE.json'])
    audit.require('wrapper/schema', value['schema'] == 'hepta.hcsn.fixed-H.wrapper-failure.v1')
    audit.require('wrapper/seed', value['seed'] == seed)
    audit.require('wrapper/failure', value['status'] == 'wrapper_failure' and value['scientific_success'] is False)
    audit.require('wrapper/bundle', value['bundle_sha256'] == BUNDLE_SHA)
    for name in ('stdout', 'stderr'):
        info, log = value['logs'][name], members[name+'.log']
        audit.require('wrapper/'+name+'/retained_bytes', info['retained_bytes'] == len(log))
        if not info['truncated']:
            audit.require('wrapper/'+name+'/whole_log', info['total_bytes'] == len(log) and info['sha256'] == sha(log))
        else:
            audit.require('wrapper/'+name+'/truncation', info['total_bytes'] > len(log) == 65536)
    return value


def audit_durations(audit, result):
    expected = {'initial_hcsn_fit_features', 'reservoir_fit_features',
                'hcsn_frozen_ce_newton_optimization', 'matched_tanh_reservoir_ce_newton_optimization',
                'hcsn_frozen_ridge_optimization', 'joint_optimization', 'initial_hcsn_development_features',
                'joint_fit_evaluation_features', 'joint_development_features', 'reservoir_development_features'}
    phases, envelope = result['phases'], result['compute_envelope']
    complete = result['status'] == 'completed'
    audit.require('timing/phase_names', set(phases) == expected if complete else set(phases) <= expected)
    totals = {}
    for clock in ('wall_seconds', 'cpu_seconds'):
        total = float(envelope[clock])
        audit.require('timing/envelope/'+clock, math.isfinite(total) and total >= 0)
        durations = [float(value[clock]) for value in phases.values()]
        audit.require('timing/phases/'+clock, all(math.isfinite(x) and x >= 0 for x in durations))
        totals[clock] = math.fsum(durations)
        audit.require('timing/sum/'+clock, totals[clock] <= total+1e-6*(1+total),
                      dict(phase_sum=totals[clock], envelope=total))
    return dict(phase_sums=totals, order='durations do not independently prove execution order')


def audit_seed(path, seed, spec, manifest, data):
    report = dict(seed=seed, path=str(path), status='missing', eligible_for_complete_aggregate=False)
    if not path.exists():
        return report
    audit = Audit()
    try:
        if path.stat().st_size > LIMIT:
            raise ValueError('archive file exceeds 16 MiB bound')
        raw = path.read_bytes()
        report['archive_sha256'] = sha(raw)
        members = read_zip(raw)
        report['members'] = {k: dict(bytes=len(v), sha256=sha(v)) for k, v in members.items()}
        if set(members) == {'WRAPPER_FAILURE.json', 'stdout.log', 'stderr.log'}:
            report.update(status='wrapper_failure', wrapper=audit.section('wrapper', audit_wrapper, members, seed))
        else:
            audit.require('archive/four_members', set(members) == MEMBERS)
            if set(members) != MEMBERS:
                raise ValueError('scientific archive requires exactly four named members')
            result, trace = strict_json(members['RESULTS.json']), strict_json(members['TRACE.json'])
            parameters, outputs = read_npz(members['PARAMETERS.npz']), read_npz(members['OUTPUTS.npz'])
            report.update(status=result.get('status'), result=result, parameter_keys=sorted(parameters), output_keys=sorted(outputs))
            complete = result['status'] == 'completed'
            audit.require('identity/schema', result['schema'] == 'hepta.hcsn.fixed-H.pilot-results.v1')
            audit.require('identity/seed', result['seed'] == seed)
            audit.require('identity/status', result['status'] in ('completed', 'failed', 'budget_exhausted'))
            audit.require('identity/protocol', result['protocol_sha256'] == PROTOCOL_SHA)
            audit.require('identity/source', result['source_sha256'] == SOURCES)
            audit.require('identity/payload_hashes', result['output_sha256'] == {k: sha(members[k]) for k in MEMBERS-{'RESULTS.json'}})
            if 'data_manifest' in result or complete:
                audit.require('identity/data', result.get('data_manifest') == manifest)
            body_keys = tuple(initial_parameters(seed)[0])
            parameter_keys = ({'body0_'+k for k in body_keys} | {'body_joint_'+k for k in body_keys}
                | {'head_'+arm for arm in spec['arms']} | {'head_joint_last_retained', 'reservoir_B',
                    'hcsn_mean', 'hcsn_scale', 'reservoir_mean', 'reservoir_scale'})
            output_keys = ({split+'_'+kind for split in ('fit', 'development') for kind in ('y', 'ids')}
                | {source+'_'+split+'_features' for source in ('hcsn_initial', 'hcsn_joint', 'reservoir')
                    for split in ('fit', 'development')}
                | {arm+'_'+split+'_logits' for arm in spec['arms'] for split in ('fit', 'development')})
            trace_keys = set(spec['arms'])-{'hcsn_initial'}
            for label, actual, expected in (('parameters', set(parameters), parameter_keys),
                                            ('outputs', set(outputs), output_keys), ('trace', set(trace), trace_keys)):
                audit.require('schema/'+label, actual == expected if complete else actual <= expected,
                              dict(missing=sorted(expected-actual), unexpected=sorted(actual-expected)))
            audit.section('initialization', audit_initial, seed, parameters, outputs, data, complete)
            prediction = audit.section('predictions', audit_predictions, parameters, outputs, result, data, spec['arms'])
            report['recomputed_metrics'] = prediction['recomputed'] if prediction else {}
            for arm in ('hcsn_frozen_ce_newton', 'matched_tanh_reservoir_ce_newton', 'hcsn_frozen_ridge'):
                if arm not in trace:
                    audit.require('optimizer/'+arm+'/presence', not complete)
                    continue
                prefix, feature = ('reservoir', 'reservoir_fit_features') if arm.startswith('matched_') else ('hcsn', 'hcsn_initial_fit_features')
                z = design(outputs[feature], parameters[prefix+'_mean'], parameters[prefix+'_scale'])
                args = (trace[arm], z, data['fit_y'], parameters['head_hcsn_initial'], parameters.get('head_'+arm))
                if arm == 'hcsn_frozen_ridge':
                    audit.section(arm, audit_ridge, *args)
                else:
                    audit.section(arm, audit_newton, *args, spec['frozen_ce'])
            if trace.get('hcsn_joint_adam'):
                audit.section('hcsn_joint_adam', audit_adam, trace['hcsn_joint_adam'], seed, parameters, data, spec['joint'])
            elif complete:
                audit.require('adam/presence', False)
            audit.section('durations', audit_durations, result)
            if complete:
                audit.require('protocol/endpoint_lock', result.get('all_fit_endpoints_locked_before_development') is True)
                audit.require('protocol/optimizer_status', result['optimizer_status'] == {k: v.get('status') for k, v in trace.items()})
                audit.require('protocol/arm_metrics', set(result['metrics']) == set(spec['arms']))
                for arm in spec['arms']:
                    audit.require('protocol/'+arm+'/metric_splits', set(result['metrics'][arm]) == {'fit', 'development'})
                audit.require('protocol/body_head_size', result['parameters']['body'] == 72 and result['parameters']['head'] == 70)
                expected_work = {'initial_fit_forward': 128, 'joint_forward': 960, 'initial_dev_forward': 256,
                                 'joint_fit_evaluation_forward': 128, 'joint_dev_forward': 256}
                for phase, rows in expected_work.items():
                    work = result['work'][phase]
                    audit.require('work/'+phase, work['timesteps'] == rows*8 and work['population_linear_solves'] == rows*24)
                work = result['work']['joint_reverse']
                audit.require('work/joint_reverse', work['controller_adjoint_solves'] == 7680 and work['population_adjoint_solves'] == 23040)
            report['eligible_for_complete_aggregate'] = complete and not audit.errors
    except Exception as error:
        audit.errors.append(dict(check='archive_processing', exception=type(error).__name__, detail=str(error)))
        if report['status'] == 'missing':
            report['status'] = 'unreadable'
    report['audit'] = audit.report()
    return report


def summary(values):
    ordered = sorted(values)
    x = np.array([values[k] for k in ordered], dtype=float)
    return dict(n=len(x), seeds=ordered, values={str(k): values[k] for k in ordered},
                mean=float(x.mean()) if len(x) else None,
                sample_std=float(x.std(ddof=1)) if len(x) > 1 else None)


def aggregate(reports, arms):
    usable = {r['seed']: r for r in reports if r['eligible_for_complete_aggregate']}
    result = dict(planned_seeds=list(SEEDS), verified_complete_seeds=sorted(usable),
                  complete_five_seed_aggregate=set(usable) == set(SEEDS),
                  excluded=[dict(seed=r['seed'], status=r['status'], audit_passed=r.get('audit', {}).get('passed'))
                            for r in reports if r['seed'] not in usable], arms={}, paired_differences={})
    for arm in arms:
        result['arms'][arm] = {}
        for split in ('fit', 'development'):
            result['arms'][arm][split] = {metric: summary({s: r['recomputed_metrics'][arm][split][metric] for s, r in usable.items()})
                                           for metric in ('mean_ce', 'correct', 'accuracy')}
    for left, right in itertools.combinations(arms, 2):
        result['paired_differences'][left+' minus '+right] = {
            split: {metric: summary({s: r['recomputed_metrics'][left][split][metric]-r['recomputed_metrics'][right][split][metric]
                                     for s, r in usable.items()}) for metric in ('mean_ce', 'correct', 'accuracy')}
            for split in ('fit', 'development')}
    result['timing_by_phase'] = {}
    phases = sorted(set().union(*(set(r['result']['phases']) for r in usable.values())))
    for phase in phases:
        result['timing_by_phase'][phase] = {clock: summary({s: r['result']['phases'][phase][clock]
            for s, r in usable.items() if phase in r['result']['phases']}) for clock in ('wall_seconds', 'cpu_seconds')}
    return result


def run(results):
    spec_bytes, data_bytes, manifest_bytes = [(HERE/name).read_bytes() for name in
        ('PROTOCOL.json', 'data/DATA.npz', 'data/DATA_MANIFEST.json')]
    if (sha(spec_bytes), sha(data_bytes), sha(manifest_bytes)) != (PROTOCOL_SHA, DATA_SHA, MANIFEST_SHA):
        raise ValueError('local pinned protocol/data identity mismatch')
    spec, manifest, data = strict_json(spec_bytes), strict_json(manifest_bytes), read_npz(data_bytes)
    reports = [audit_seed(results/f'SEED_{seed}.zip', seed, spec, manifest, data) for seed in SEEDS]
    return dict(schema='hepta.hcsn.fixed-H.saved-data-audit.v1', created_utc=datetime.now(timezone.utc).isoformat(),
        frozen_commit=COMMIT, auditor_sha256=sha(Path(__file__).read_bytes()), protocol_sha256=PROTOCOL_SHA,
        data_sha256=DATA_SHA, data_manifest_sha256=MANIFEST_SHA, source_sha256=SOURCES,
        local_scientific_sources_match={name: (HERE.parent/name).exists() and sha((HERE.parent/name).read_bytes()) == digest
                                        for name, digest in SOURCES.items()},
        tolerances=dict(default_absolute=ATOL, default_relative=RTOL, linear_scaled_residual=1e-10),
        scope=dict(fitting_performed=False, physics_replayed=False, bp_replayed=False,
                   feature_authenticity='conditional on retained features; source identities are evidence, not execution attestation',
                   adam_gradients='saved gradients replayed; gradient equations not recomputed',
                   armijo='independent objective plus recorded exact decision; roundoff-ambiguous trials listed',
                   endpoint_lock='recorded contract assertion; the boolean is not independent proof of execution order',
                   failure_logs='truncated logs cannot reproduce full original log SHA256'),
        interpretation=spec['interpretation']+[
            'All development observations were previously exposed; these are not independent test estimates.',
            'Initial arm trains zero parameters; frozen CE/ridge and reservoir train 70 head parameters; joint trains 142.',
            'Ridge uses a squared-loss objective; CE/Newton and Adam optimize different spaces and objective scales.',
            'Available-case summaries never impute missing seeds and are not the complete five-seed result.',
            'Mean/std and paired differences are descriptive; no significance or superiority claim is inferred.'],
        status_counts=dict(Counter(r['status'] for r in reports)), seeds=reports,
        aggregate=aggregate(reports, spec['arms']))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--results', type=Path, default=HERE/'results')
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    report = run(args.results)
    with args.output.open('x') as stream:
        json.dump(report, stream, indent=2, allow_nan=False)
        stream.write('\n')
    print(json.dumps(dict(status_counts=report['status_counts'],
                         verified_complete_seeds=report['aggregate']['verified_complete_seeds'],
                         complete=report['aggregate']['complete_five_seed_aggregate'])))
