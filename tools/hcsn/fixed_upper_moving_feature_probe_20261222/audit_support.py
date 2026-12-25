"""Independent saved-array algebra for the moving-feature probe; no fitting or ODE calls."""
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import numpy as np
from scipy.special import expit

HERE = Path(__file__).resolve().parent
BASE = HERE.parent
BASE_SHA = '6d337122126056f582d2ce80f115d33f7f740a1a6afcaf9c4933e8fcd8b25bac'
HISTORY_SHA = '91159cdc4cf0e24d5922312eaa2a3375753cfd6c6a675ad30a1a0b4d26e110bb'
def module(path, digest, name):
    if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
        raise ValueError('independent algebra/reader source identity differs: '+str(path))
    spec = importlib.util.spec_from_file_location(name, path)
    value = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(value)
    return value
base = module(BASE/'fixed_upper_pilot_20261222'/'audit_results.py', BASE_SHA, 'moving_probe_independent_base')
history = module(BASE/'fixed_upper_history_probe_20261222'/'audit_results.py', HISTORY_SHA, 'moving_probe_independent_reader')
sha, strict_json, numeric_npz = base.sha, base.strict_json, history.numeric_npz
NEW = dict(moving_mr_last6=6, moving_cr_last6=6, moving_mr_history48=48, moving_cr_history48=48)
SAVED = dict(reservoir_last6=6, reservoir_history48=48, input_flat40=40)
SEEDS = (11, 29, 47, 71, 101)
KEYS = ('U', 'V', 'bias', 'offset')


def identity(a):
    return dict(shape=list(a.shape), dtype=str(a.dtype), sha256=sha(np.ascontiguousarray(a).tobytes()))


class Scoped:
    """Two differently rounded linear residuals must each meet the original fixed gate."""
    def __init__(self, audit, prefix):
        self.audit, self.prefix, self.residual_comparisons = audit, prefix, []

    def require(self, name, condition, detail=None):
        self.audit.require(self.prefix+'/'+name, condition, detail)

    def close(self, name, actual, expected, **options):
        if name.endswith('/saved_residual'):
            saved, independent = float(actual), float(expected)
            self.require(name+'/both_original_gates', math.isfinite(saved) and math.isfinite(independent)
                         and 0 <= saved < 1e-10 and 0 <= independent < 1e-10,
                         dict(saved=saved, independent=independent))
            self.residual_comparisons.append(dict(check=name, saved=saved, independent=independent,
                                                  difference=abs(saved-independent)))
        else:
            self.audit.close(self.prefix+'/'+name, actual, expected, **options)


def restore_trace(value, arrays, refs, path='trace'):
    if isinstance(value, dict):
        if 'npz' in value:
            if set(value) != {'npz', 'key', 'shape', 'dtype'} or value['npz'] != 'PARAMETERS.npz':
                raise ValueError('invalid dense trace reference')
            if value['key'] != path or path in refs or value['dtype'] != 'float64':
                raise ValueError('aliased or misplaced dense trace reference')
            arm = path.split('__')[1]
            if arm not in NEW or path.rsplit('__', 1)[-1] not in ('weights', 'gradient', 'direction'):
                raise ValueError('unexpected trace matrix')
            array = arrays[path]
            if array.shape != (NEW[arm]+1, 10) or list(array.shape) != value['shape'] or array.dtype != np.float64:
                raise ValueError('trace matrix shape/dtype differs')
            refs.add(path)
            return array
        return {key: restore_trace(child, arrays, refs, path+'__'+key) for key, child in value.items()}
    if isinstance(value, list):
        if value and isinstance(value[0], list):
            raise ValueError('dense trace matrix not stored losslessly')
        return [restore_trace(child, arrays, refs, path+'__'+str(i)) for i, child in enumerate(value)]
    return value


def raw_features(outputs, split, name):
    if name in NEW:
        observation = outputs['moving_'+split+'_observations']
        times = (9,) if name.endswith('last6') else range(2, 10)
        channels = (2, 1) if '_mr_' in name else (0, 1)
        return np.column_stack([observation[:, time, 1, cell, channel]
                                for time in times for cell in range(3) for channel in channels])
    if name == 'input_flat40':
        return outputs[split+'_x'].reshape(-1, 40)
    return outputs['reservoir_history48_'+split+'_features'][:, -6:] if name.endswith('last6') else outputs[name+'_'+split+'_features']


def design(raw, mean, scale):
    return np.column_stack(((raw-mean)/scale, np.ones(len(raw))))


def initial(audit, seed, p, r, spec, complete):
    cfg, settings = spec['network'], spec['initialization']
    x, v, b = settings['initial_state']
    mu, diffusion, discount = (cfg['physics'][k] for k in ('mu', 'diffusion', 'discount'))
    positive = (-mu+math.sqrt(mu*mu+4*diffusion*discount))/(2*diffusion)
    negative = (-mu-math.sqrt(mu*mu+4*diffusion*discount))/(2*diffusion)
    length = cfg['physics']['upper']-b
    def hitting(position):
        y = position-b
        return (positive*math.exp(negative*y)-negative*math.exp(negative*length-positive*(length-y)))/(
            positive-negative*math.exp((negative-positive)*length))
    delta = math.exp(-discount*cfg['physics']['delay'])
    eta = -math.expm1(-discount*cfg['physics']['delay'])
    hx, hr = hitting(x), hitting(cfg['physics']['reset'])
    risk = eta*hx*(2-hx)/(eta+delta*(1-hr)**2)
    reference = [np.zeros(5), np.tile([x-b, risk], 3)]
    lo, hi = settings['boundary_box_reference']
    q = (b-lo)/(hi-lo)
    logit = math.log(q)-math.log1p(-q)
    rng = np.random.Generator(np.random.PCG64(seed))
    expected = {}
    for layer, width in enumerate((5, 6)):
        u = settings['affine_sd']*rng.standard_normal((3, width))/math.sqrt(width)
        w = settings['affine_sd']*rng.standard_normal((3, width))/math.sqrt(width)
        bn, on = rng.standard_normal(3), rng.standard_normal(3)
        expected.update({f'body_U_{layer}': u, f'body_V_{layer}': w,
                         f'body_bias_{layer}': settings['reference_drive']-u@reference[layer]+settings['bias_noise_sd']*bn,
                         f'body_offset_{layer}': logit-w@reference[layer]+settings['offset_noise_sd']*on})
    expected['initial_state'] = np.tile([x, v, b], (2, 3, 1))
    for key, value in expected.items():
        if key in p:
            audit.close('initial/'+key, p[key], value, atol=2e-13, rtol=2e-13)
        else:
            audit.require('initial/'+key, not complete)
    if complete:
        audit.require('initial/counts', r['initialization']['body_parameters'] == 78 and
                      r['initialization']['state_coordinates'] == 18)
        audit.close('initial/reference_risk', r['initialization']['reference_messages'][1], reference[1])
        audit.close('initial/reference_logit', r['initialization']['reference_logit'], logit)
        digest = hashlib.sha256(json.dumps(r['network_configuration'], sort_keys=True,
                               separators=(',', ':'), allow_nan=False).encode())
        for key in KEYS:
            for layer in range(2):
                value = p[f'body_{key}_{layer}']
                digest.update(key.encode())
                digest.update(json.dumps(value.shape).encode())
                digest.update(value.tobytes())
        audit.require('initial/parameter_signature', digest.hexdigest() == r['frozen_body_signature'])
    return dict(independent_reference_risk=risk, learned_body_updates=0, ode_forward_calls=0)


def histories(audit, p, o, r, spec, complete):
    lo, hi = spec['initialization']['boundary_box_reference']
    alpha = -math.expm1(-spec['network']['phase']['relaxation']*spec['network']['phase']['dt'])
    for split, maximum in (('fit', 128), ('development', 256)):
        prefix = 'moving_'+split
        if prefix+'_states' not in o:
            audit.require('history/'+prefix, not complete)
            continue
        state, obs, jac = (o[prefix+'_'+tail] for tail in ('states', 'observations', 'mr_jacobians'))
        rows = len(state)
        audit.require('history/'+prefix+'/shapes', state.shape == (rows, 10, 2, 3, 3)
                      and obs.shape == (rows, 10, 2, 3, 4) and jac.shape == (rows, 10, 2, 3, 2, 2)
                      and rows <= maximum and (not complete or rows == maximum))
        audit.require('history/'+prefix+'/work', r['work'][prefix]['completed_rows'] == rows
                      and rows <= r['work'][prefix]['attempted_rows'] <= min(maximum, rows+1))
        audit.require('history/'+prefix+'/counts', r['work'][prefix]['macrosteps_per_row'] == 9
                      and r['work'][prefix]['flush_macrosteps_per_row'] == 1
                      and r['work'][prefix]['cells_per_macrostep'] == 6
                      and r['work'][prefix]['rk4_rhs_per_cell_macrostep'] == 16
                      and r['work'][prefix]['body_vjp_calls'] == 0
                      and r['work'][prefix]['runtime_cost_inverse_calls'] == 0)
        if not rows:
            continue
        audit.close('history/'+prefix+'/initial', state[:, 0], np.broadcast_to(p['initial_state'], (rows, 2, 3, 3)))
        audit.close('history/'+prefix+'/margin', obs[..., 2], state[..., 0]-state[..., 2])
        audit.close('history/'+prefix+'/actual_boundary', obs[..., 3], state[..., 2])
        audit.require('history/'+prefix+'/bounds', np.all((state[..., 2] >= lo-2e-13) &
                      (state[..., 2] <= hi+2e-13)) and np.all((obs[..., :2] >= -2e-13) &
                      (obs[..., :2] <= 1+2e-13)))
        audit.close('history/'+prefix+'/margin_jacobian', jac[..., 0, :],
                    np.broadcast_to([1., -1.], jac[..., 0, :].shape), atol=0, rtol=0)
        audit.require('history/'+prefix+'/risk_x_and_positive_det', np.all(jac[..., 1, 0] <= 2e-13)
                      and np.all(jac[..., 1, 0]+jac[..., 1, 1] > 0))
        for step in range(9):
            messages = [o[split+'_x'][:rows, step] if step < 8 else np.zeros((rows, 5)),
                        obs[:, step, 0][:, :, [2, 1]].reshape(rows, 6)]
            for layer, message in enumerate(messages):
                target = lo+(hi-lo)*expit(message@p[f'body_V_{layer}'].T+p[f'body_offset_{layer}'])
                before = state[:, step, layer, :, 2]
                audit.close(f'history/{prefix}/boundary_step{step+1}_layer{layer}',
                            state[:, step+1, layer, :, 2], before+alpha*(target-before),
                            atol=2e-13, rtol=2e-13)
    return dict(replayed='boundary relaxation from saved old messages only',
                ode_state_integration=False, risk_call_authenticity='conditional on saved observations')


def diagnostics(audit, p, o, r, complete):
    for split in ('fit', 'development'):
        saved = r.get('diagnostics', {}).get(split)
        if saved is None:
            audit.require('diagnostics/'+split+'/available', not complete)
            continue
        for name in NEW:
            raw = raw_features(o, split, name)
            z = design(raw, p['mean_'+name], p['scale_'+name])
            entry = saved[name]
            center = raw-raw[0]
            center -= center.mean(axis=0)
            norms = np.sqrt(np.sum(center*center, axis=0))
            singular = np.linalg.svd(z, compute_uv=False)
            threshold = max(z.shape)*np.finfo(float).eps*singular[0]
            rank = int(np.count_nonzero(singular > threshold))
            label = 'diagnostics/'+split+'/'+name
            audit.require(label+'/constant', entry['constant_columns_ptp'] == np.flatnonzero(np.ptp(raw, axis=0) == 0).tolist())
            audit.close(label+'/ptp', entry['column_ptp'], np.ptp(raw, axis=0))
            audit.close(label+'/singular', entry['standardized_design_singular_values'], singular)
            audit.close(label+'/threshold', entry['rank_tolerance'], threshold)
            audit.require(label+'/rank', entry['rank'] == rank and entry['rows'] == len(raw) and entry['features'] == NEW[name])
            condition = None if rank < z.shape[1] else float(singular[0]/singular[-1])
            if condition is None:
                audit.require(label+'/condition', entry['condition_number'] is None)
            else:
                audit.close(label+'/condition', entry['condition_number'], condition)
            for pair, column in enumerate(range(0, NEW[name], 2)):
                denominator = norms[column]*norms[column+1]
                want = None if denominator == 0 else float(center[:, column]@center[:, column+1]/denominator)
                got = entry['within_cell_channel_correlations'][pair]
                audit.require(label+'/pair_order_'+str(pair), got['columns'] == [column, column+1])
                if want is None:
                    audit.require(label+'/correlation_'+str(pair), got['correlation'] is None)
                else:
                    audit.close(label+'/correlation_'+str(pair), got['correlation'], want)
        jac = o['moving_'+split+'_mr_jacobians']
        state = o['moving_'+split+'_states']
        singular = np.linalg.svd(jac, compute_uv=False)
        determinant = jac[..., 0, 0]*jac[..., 1, 1]-jac[..., 0, 1]*jac[..., 1, 0]
        small, large = singular[..., 1], singular[..., 0]
        want = dict(determinant_min=determinant.min(), determinant_max=determinant.max(),
                    singular_min=small.min(), singular_max=large.max(),
                    x_le_boundary_fraction=np.mean(state[..., 0] <= state[..., 2]),
                    x_ge_upper_fraction=np.mean(state[..., 0] >= 1.75),
                    top_selected_history_determinant_min=determinant[:, 2:10, -1].min())
        for key, value in want.items():
            audit.close('diagnostics/'+split+'/geometry/'+key, saved['geometry'][key], value)
        condition = None if np.any(small == 0) else np.max(large/small)
        if condition is None:
            audit.require('diagnostics/'+split+'/geometry/condition', saved['geometry']['condition_max'] is None)
        else:
            audit.close('diagnostics/'+split+'/geometry/condition', saved['geometry']['condition_max'], condition)
    return dict(selection_performed=False)


def head_math(audit, p, o, r, trace, data, spec, complete):
    metrics, endpoints = {}, {}
    for name, width in {**NEW, **SAVED}.items():
        prefix = '' if name in NEW else 'baseline_'
        keys = {kind: prefix+kind+'_'+name for kind in ('mean', 'scale', 'prior', 'head')}
        if keys['mean'] not in p:
            audit.require('math/'+name+'/available', not complete)
            continue
        raw = raw_features(o, 'fit', name)
        audit.require('math/'+name+'/fit_shape', raw.shape == (128, width))
        mean, scale, prior = (p[keys[k]] for k in ('mean', 'scale', 'prior'))
        audit.close('math/'+name+'/mean', mean, raw.mean(axis=0))
        audit.close('math/'+name+'/scale', scale, np.maximum(raw.std(axis=0), 1e-4))
        audit.require('math/'+name+'/zero_prior', prior.shape == (width+1, 10) and np.count_nonzero(prior) == 0)
        z = design(raw, mean, scale)
        if name in NEW and name in trace:
            local = Scoped(audit, name)
            retained = p.get('last_retained_head_'+name)
            detail = base.audit_newton(local, trace[name], z, data['fit_y'], prior, retained, spec['frozen_ce'])
            detail['residual_comparisons'] = local.residual_comparisons
            endpoints[name] = detail
            if keys['head'] in p:
                audit.close('math/'+name+'/retained_endpoint', p[keys['head']], retained)
        if keys['head'] not in p:
            audit.require('math/'+name+'/returned_endpoint', not complete)
            continue
        head = p[keys['head']]
        metrics[name] = {}
        for split in ('fit', 'development'):
            key = name+'_'+split+'_logits'
            if key not in o:
                audit.require('prediction/'+key+'/available', not complete)
                continue
            values = raw_features(o, split, name)
            audit.close('prediction/'+name+'/'+split+'/features', o[name+'_'+split+'_features'], values, atol=0, rtol=0)
            logits = design(values, mean, scale)@head
            audit.close('prediction/'+key, o[key], logits)
            recomputed, _ = base.metrics(logits, data[split+'_y'])
            base.check_values(audit, 'prediction/'+key, r['metrics'][name][split], recomputed)
            metrics[name][split] = recomputed
    return dict(metrics=metrics, endpoints=endpoints)


def nested(audit, p, o, data):
    records = {}
    for channel in ('mr', 'cr'):
        last, full = 'moving_'+channel+'_last6', 'moving_'+channel+'_history48'
        if not all('head_'+name in p for name in (last, full)):
            continue
        zl = design(raw_features(o, 'fit', last), p['mean_'+last], p['scale_'+last])
        zf = design(raw_features(o, 'fit', full), p['mean_'+full], p['scale_'+full])
        audit.close('nested/'+channel+'/design', zl, np.column_stack((zf[:, 42:48], zf[:, -1])))
        embedded = np.zeros_like(p['head_'+full])
        embedded[42:48], embedded[-1] = p['head_'+last][:6], p['head_'+last][-1]
        fl, _, _ = base.ce_values(zl, data['fit_y'], p['head_'+last], p['prior_'+last])
        fe, _, _ = base.ce_values(zf, data['fit_y'], embedded, p['prior_'+full])
        ff, _, gradient = base.ce_values(zf, data['fit_y'], p['head_'+full], p['prior_'+full])
        audit.close('nested/'+channel+'/embedded_objective', fe['objective'], fl['objective'])
        gap = float(np.sum(gradient*gradient)/2)
        rounding = 1e-10*(1+abs(fe['objective'])+abs(ff['objective']))
        audit.require('nested/'+channel+'/regularized_fit_objective', ff['objective'] <= fe['objective']+gap+rounding)
        records[channel] = dict(last=fl['objective'], full=ff['objective'],
                                gradient_strong_convexity_gap_bound=gap, numeric_comparison_allowance=rounding)
    return records


def durations(audit, r, spec, complete):
    expected = {'network_construction', 'initialization', 'moving_fit', 'fit_standardization',
                'moving_development', 'new_endpoint_scoring', 'saved_baseline_validation', 'fixed_diagnostics'}
    expected.update(name+'_optimization' for name in NEW)
    phases, envelope = r['phases'], r['compute_envelope']
    audit.require('timing/phase_set', set(phases) == expected if complete else set(phases) <= expected)
    for clock in ('wall_seconds', 'cpu_seconds'):
        parts, total = [float(p[clock]) for p in phases.values()], float(envelope[clock])
        audit.require('timing/'+clock+'/finite_nonnegative', math.isfinite(total) and total >= 0 and
                      all(math.isfinite(value) and value >= 0 for value in parts))
        audit.require('timing/'+clock+'/sum', math.fsum(parts) <= total+1e-6*(1+total))
    if complete:
        audit.require('timing/within_envelope', envelope['wall_seconds'] < spec['limits']['per_seed_wall_seconds'])
        audit.require('timing/recorded_order', 0 <= r['fit_endpoints_lock_elapsed_seconds'] <=
                      r['first_development_feature_start_elapsed_seconds'] <= envelope['wall_seconds'])
        audit.require('timing/recorded_lock', r['all_fit_endpoints_locked_before_development'] is True)
    return dict(scope='Durations and recorded markers only; these do not independently attest execution ordering.')
