"""Audit the frozen history probe without fitting or neural physics/BP replay."""
import argparse
from collections import Counter
from datetime import datetime, timezone
import hashlib
import importlib.util
import io
import json
import math
from pathlib import Path
import re
import zipfile
import numpy as np

HERE = Path(__file__).resolve().parent
PILOT = HERE.parent/'fixed_upper_pilot_20261222'
BASE_SHA = '6d337122126056f582d2ce80f115d33f7f740a1a6afcaf9c4933e8fcd8b25bac'
COMMIT = 'be0f7beed3ed515a9b572953a54dc1fd088d0419'
PROTOCOL_SHA = '22a73c86e8e721b16b03bc3b158d3ba28e30ddc39618b6c19f93d493b67a8673'
RUNNER_SHA = 'ab669c53d0602e842ebb32e1084736a24b293d02c98e9274d4e0021ef798173e'
BUNDLE_SHA = '3ae956c2cda2b910071db46e8d5adabb172f7562fa0cead1e4de5db89748d578'
base_path = PILOT/'audit_results.py'
if hashlib.sha256(base_path.read_bytes()).hexdigest() != BASE_SHA:
    raise ValueError('independent base auditor identity differs')
module_spec = importlib.util.spec_from_file_location('hcsn_independent_pilot_auditor', base_path)
base = importlib.util.module_from_spec(module_spec)
module_spec.loader.exec_module(base)
DIM = dict(hcsn_last6=6, hcsn_history48=48, reservoir_last6=6, reservoir_history48=48, input_flat40=40)
MEMBERS = {'RESULTS.json', 'TRACE.json', 'PARAMETERS.npz', 'OUTPUTS.npz'}
SEEDS, LIMIT = base.SEEDS, 16*1024*1024
sha, strict_json, Audit = base.sha, base.strict_json, base.Audit
SOURCES = {**base.SOURCES, 'fixed_upper_history_probe_20261222/PROTOCOL.json': PROTOCOL_SHA,
           'fixed_upper_history_probe_20261222/run_seed.py': RUNNER_SHA}


class Scoped:
    def __init__(self, audit, prefix):
        self.audit, self.prefix = audit, prefix

    def require(self, label, condition, detail=None):
        self.audit.require(self.prefix+'/'+label, condition, detail)

    def close(self, label, actual, expected, **options):
        self.audit.close(self.prefix+'/'+label, actual, expected, **options)


def numeric_npz(raw):
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        entries = archive.infolist()
        if len(entries) > 4096 or len({e.filename for e in entries}) != len(entries):
            raise ValueError('duplicate/excessive NPZ entries')
        if sum(e.file_size for e in entries) > LIMIT:
            raise ValueError('expanded NPZ payload exceeds 16 MiB')
        arrays = {}
        for entry in entries:
            if not re.fullmatch('[A-Za-z0-9_]+[.]npy', entry.filename):
                raise ValueError('unexpected NPZ member name')
            raw_array = archive.read(entry)
            stream = io.BytesIO(raw_array)
            version = np.lib.format.read_magic(stream)
            if version not in ((1, 0), (2, 0)):
                raise ValueError('unsupported NPY version')
            reader = np.lib.format.read_array_header_1_0 if version == (1, 0) else np.lib.format.read_array_header_2_0
            shape, _, dtype = reader(stream)
            if dtype.kind not in 'fiu' or math.prod(shape)*dtype.itemsize != len(raw_array)-stream.tell():
                raise ValueError('NPY dtype/payload mismatch')
            value = np.load(io.BytesIO(raw_array), allow_pickle=False)
            if not np.isfinite(value).all():
                raise ValueError('nonfinite array')
            arrays[entry.filename[:-4]] = value
    return arrays


def restore_trace(value, arrays, references, path='trace'):
    if isinstance(value, dict):
        if 'npz' in value:
            if set(value) != {'npz', 'key', 'shape', 'dtype'} or value['npz'] != 'PARAMETERS.npz':
                raise ValueError('invalid trace reference schema')
            if value['key'] != path or path in references or value['dtype'] != 'float64':
                raise ValueError('aliased/misplaced trace reference')
            arm = path.split('__')[1]
            if arm not in DIM or path.rsplit('__', 1)[-1] not in ('weights', 'gradient', 'direction'):
                raise ValueError('unexpected dense optimizer matrix')
            array = arrays[path]
            if array.shape != (DIM[arm]+1, 10) or list(array.shape) != value['shape'] or array.dtype != np.dtype('float64'):
                raise ValueError('trace matrix shape/dtype mismatch')
            references.add(path)
            return array
        return {key: restore_trace(child, arrays, references, path+'__'+key) for key, child in value.items()}
    if isinstance(value, list):
        if value and isinstance(value[0], list):
            raise ValueError('dense matrix inlined instead of losslessly referenced')
        return [restore_trace(child, arrays, references, path+'__'+str(i)) for i, child in enumerate(value)]
    return value


def representation(outputs, data, split, arm):
    n = len(data[split+'_y'])
    if arm.startswith('hcsn_'):
        h = outputs['hcsn_'+split+'_history']
        if h.shape != (n, 8, 3, 2):
            raise ValueError('full HCSN history unavailable')
        return h[:, -1].reshape(n, 6) if arm == 'hcsn_last6' else h.reshape(n, 48)
    if arm.startswith('reservoir_'):
        h = outputs['reservoir_'+split+'_history']
        if h.shape != (n, 8, 6):
            raise ValueError('full reservoir history unavailable')
        return h[:, -1] if arm == 'reservoir_last6' else h.reshape(n, 48)
    inputs = outputs[split+'_x']
    if inputs.shape != (n, 8, 5):
        raise ValueError('full input representation unavailable')
    return inputs.reshape(n, 40)


def design(outputs, parameters, data, arm, split='fit'):
    raw = representation(outputs, data, split, arm)
    mean, scale = parameters['mean_'+arm], parameters['scale_'+arm]
    if mean.shape != (DIM[arm],) or scale.shape != mean.shape or np.any(scale <= 0):
        raise ValueError('standardization dimensions/positive scale mismatch')
    return np.column_stack(((raw-mean)/scale, np.ones(len(raw))))


def initial_and_histories(audit, seed, parameters, outputs, result, data, complete):
    body, _ = base.initial_parameters(seed)
    for key, value in body.items():
        name = 'body0_'+key
        if name in parameters:
            audit.close('initial/'+key, parameters[name], value, atol=2e-13, rtol=2e-13)
        else:
            audit.require('initial/'+key, not complete)
    matrix = np.random.Generator(np.random.PCG64(seed+10000)).standard_normal((6, 5))/math.sqrt(5)
    if 'reservoir_B' in parameters:
        audit.close('initial/reservoir_B', parameters['reservoir_B'], matrix, atol=2e-13, rtol=2e-13)
    else:
        audit.require('initial/reservoir_B', not complete)
    for split in ('fit', 'development'):
        rows = len(data[split+'_y'])
        for kind in ('x', 'y', 'ids'):
            key = split+'_'+kind
            audit.require('data/'+key, np.array_equal(outputs[key], data[key]) if key in outputs else not complete)
        hkey, rkey = 'hcsn_'+split+'_history', 'reservoir_'+split+'_history'
        if hkey in outputs:
            h = outputs[hkey]
            audit.require('histories/'+hkey, h.ndim == 4 and h.shape[1:] == (8, 3, 2)
                          and len(h) <= rows and (not complete or len(h) == rows))
            audit.require('histories/'+hkey+'/rows', result['work'].get(hkey, {}).get('completed_rows', 0) == len(h))
        else:
            audit.require('histories/'+hkey, not complete)
        if rkey in outputs:
            h = outputs[rkey]
            audit.require('histories/'+rkey, h.ndim == 3 and h.shape[0] == rows and h.shape[2] == 6
                          and h.shape[1] <= 8 and (not complete or h.shape[1] == 8))
            steps = h.shape[1]
            audit.require('histories/'+rkey+'/steps', result['work'].get(rkey, {}).get('completed_timesteps', 0) == steps)
            state, values = np.zeros((rows, 6)), []
            for t in range(steps):
                drive = np.einsum('ni,ji->nj', data[split+'_x'][:, t], matrix)
                state = (state+np.tanh(drive+.2*state))/2
                values.append(state.copy())
            expected = np.stack(values, axis=1) if steps else np.empty((rows, 0, 6))
            audit.close('histories/'+rkey+'/independent_recurrence', h, expected)
        else:
            audit.require('histories/'+rkey, not complete)
    return dict(hcsn='conditional on saved history; no physics replay', reservoir='fixed recurrence recomputed')


def standardizers(audit, parameters, outputs, data, complete):
    for arm, width in DIM.items():
        keys = ['mean_'+arm, 'scale_'+arm, 'prior_'+arm]
        if not any(key in parameters for key in keys):
            audit.require('standardization/'+arm, not complete)
            continue
        raw = representation(outputs, data, 'fit', arm)
        audit.close('standardization/'+arm+'/mean', parameters[keys[0]], raw.mean(axis=0))
        audit.close('standardization/'+arm+'/scale', parameters[keys[1]], np.maximum(raw.std(axis=0), 1e-4))
        prior = parameters[keys[2]]
        audit.require('zero_prior/'+arm, prior.shape == (width+1, 10) and np.count_nonzero(prior) == 0)


def predictions(audit, parameters, outputs, result, data, complete):
    computed, missing = {}, []
    for arm, width in DIM.items():
        for split in ('fit', 'development'):
            label = arm+'_'+split
            try:
                z = design(outputs, parameters, data, arm, split)
                weights = parameters['head_'+arm]
            except (KeyError, ValueError):
                missing.append(label)
                audit.require('predictions/'+label+'/availability', not complete and label+'_logits' not in outputs
                              and split not in result.get('metrics', {}).get(arm, {}))
                continue
            audit.require('predictions/'+label+'/shape', weights.shape == (width+1, 10))
            logits = z@weights
            values, _ = base.metrics(logits, data[split+'_y'])
            computed.setdefault(arm, {})[split] = values
            if label+'_logits' in outputs:
                audit.close('predictions/'+label, outputs[label+'_logits'], logits)
            else:
                audit.require('predictions/'+label, not complete)
            saved = result.get('metrics', {}).get(arm, {}).get(split)
            if saved is not None:
                base.check_values(audit, 'metrics/'+label, saved, values)
            else:
                audit.require('metrics/'+label, not complete)
    return dict(recomputed=computed, missing=missing)


def newton_arm(audit, arm, trace, parameters, outputs, data, settings):
    return base.audit_newton(Scoped(audit, arm), trace, design(outputs, parameters, data, arm),
        data['fit_y'], np.zeros((DIM[arm]+1, 10)), parameters.get('head_'+arm), settings)


def nested_objectives(audit, parameters, outputs, trace, data):
    reports = []
    for prefix in ('hcsn', 'reservoir'):
        last, full = prefix+'_last6', prefix+'_history48'
        if 'head_'+last not in parameters or 'head_'+full not in parameters:
            reports.append(dict(generator=prefix, status='endpoints_unavailable'))
            continue
        zl, zf = design(outputs, parameters, data, last), design(outputs, parameters, data, full)
        audit.close('nested/'+prefix+'/design', zl, zf[:, 42:49])
        wl, wf = parameters['head_'+last], parameters['head_'+full]
        embedding = np.zeros_like(wf)
        embedding[42:49] = wl
        audit.close('nested/'+prefix+'/logits', zl@wl, zf@embedding)
        audit.close('nested/'+prefix+'/prior_penalty', np.sum(wl*wl), np.sum(embedding*embedding))
        fl, _, _ = base.ce_values(zl, data['fit_y'], wl, np.zeros_like(wl))
        fe, _, _ = base.ce_values(zf, data['fit_y'], embedding, np.zeros_like(wf))
        ff, _, gradient = base.ce_values(zf, data['fit_y'], wf, np.zeros_like(wf))
        audit.close('nested/'+prefix+'/embedded_objective', fl['objective'], fe['objective'])
        gap_bound = float(np.sum(gradient*gradient)/2)  # lambda=1 strong convexity.
        rounding = base.ATOL+base.RTOL*(abs(ff['objective'])+abs(fe['objective']))
        stationary = trace[full].get('status') == 'stationary'
        if stationary:
            audit.require('nested/'+prefix+'/stationary_endpoint_bound',
                          ff['objective'] <= fe['objective']+gap_bound+rounding,
                          dict(full=ff['objective'], embedded_last=fe['objective'],
                               gradient_suboptimality_bound=gap_bound, floating_allowance=rounding))
        reports.append(dict(generator=prefix, full_status=trace[full].get('status'),
            last_status=trace[last].get('status'), stationary_endpoint_test_applied=stationary,
            full_fit_penalized_objective=ff['objective'], last_fit_penalized_objective=fl['objective'],
            embedded_last_objective=fe['objective'], full_minus_last=ff['objective']-fl['objective'],
            gradient_suboptimality_bound=gap_bound, floating_allowance=rounding,
            interpretation='nested optimum theorem; no development guarantee or nonstationary-endpoint optimality claim'))
    return reports


def durations(audit, result, complete):
    expected = {'hcsn_fit_history', 'reservoir_fit_history', 'fit_standardization',
                'hcsn_development_history', 'reservoir_development_history', 'endpoint_scoring'}
    expected.update(arm+'_optimization' for arm in DIM)
    phases, envelope = result['phases'], result['compute_envelope']
    audit.require('timing/phases', set(phases) == expected if complete else set(phases) <= expected)
    for clock in ('wall_seconds', 'cpu_seconds'):
        values, total = [float(p[clock]) for p in phases.values()], float(envelope[clock])
        audit.require('timing/'+clock+'/nonnegative', math.isfinite(total) and total >= 0
                      and all(math.isfinite(v) and v >= 0 for v in values))
        audit.require('timing/'+clock+'/sum', math.fsum(values) <= total+1e-6*(1+total))
    if complete:
        audit.require('timing/recorded_lock_order', 0 <= result['fit_endpoints_lock_elapsed_seconds']
                      <= result['first_development_feature_start_elapsed_seconds'] <= envelope['wall_seconds'])
    return dict(order_evidence='recorded times do not independently attest execution order')


def wrapper(audit, members, seed):
    value = strict_json(members['WRAPPER_FAILURE.json'])
    audit.require('wrapper/schema', value['schema'] == 'hepta.hcsn.fixed-H.history-probe-wrapper-failure.v1')
    audit.require('wrapper/seed', value['seed'] == seed)
    audit.require('wrapper/status', value['status'] == 'wrapper_failure' and value['scientific_success'] is False)
    audit.require('wrapper/bundle', value['bundle_sha256'] == BUNDLE_SHA)
    for name in ('stdout', 'stderr'):
        info, raw = value['logs'][name], members[name+'.log']
        audit.require('wrapper/'+name+'/length', info['retained_bytes'] == len(raw))
        if info['truncated']:
            audit.require('wrapper/'+name+'/truncation', info['total_bytes'] > len(raw) == 65536)
        else:
            audit.require('wrapper/'+name+'/whole', info['total_bytes'] == len(raw) and info['sha256'] == sha(raw))
    return value


def audit_seed(path, seed, spec, data, manifest):
    report = dict(seed=seed, path=str(path), status='missing', eligible_for_complete_aggregate=False)
    if not path.exists():
        return report
    audit = Audit()
    try:
        if path.stat().st_size > LIMIT:
            raise ValueError('archive file exceeds 16 MiB')
        raw = path.read_bytes()
        report['archive_sha256'] = sha(raw)
        members = base.read_zip(raw)
        report['members'] = {key: dict(bytes=len(value), sha256=sha(value)) for key, value in members.items()}
        if set(members) == {'WRAPPER_FAILURE.json', 'stdout.log', 'stderr.log'}:
            report.update(status='wrapper_failure', wrapper=audit.section('wrapper', wrapper, members, seed))
            report['audit'] = audit.report()
            return report
        if set(members) != MEMBERS:
            raise ValueError('exactly four scientific members required')
        result, encoded = strict_json(members['RESULTS.json']), strict_json(members['TRACE.json'])
        parameters, outputs = numeric_npz(members['PARAMETERS.npz']), numeric_npz(members['OUTPUTS.npz'])
        report.update(status=result['status'], result=result, parameter_keys=sorted(parameters), output_keys=sorted(outputs))
        complete = result['status'] == 'completed'
        audit.require('identity/schema', result['schema'] == 'hepta.hcsn.fixed-H.history-probe-results.v1')
        audit.require('identity/status', result['status'] in ('completed', 'failed', 'budget_exhausted'))
        audit.require('identity/seed', result['seed'] == seed)
        audit.require('identity/protocol', result['protocol_sha256'] == PROTOCOL_SHA)
        audit.require('identity/commit', result['frozen_commit'] == COMMIT)
        audit.require('identity/sources', result['source_sha256'] == SOURCES)
        audit.require('identity/request', result['request_id'] == spec['cloud']['request_id_template'].format(seed=seed))
        audit.require('identity/payload_hashes', result['output_sha256'] == {key: sha(members[key]) for key in MEMBERS-{'RESULTS.json'}})
        if 'data_manifest' in result or complete:
            audit.require('identity/data_manifest', result.get('data_manifest') == manifest)
            expected_inputs = {key: dict(shape=list(value.shape), dtype=str(value.dtype),
                               sha256=sha(np.ascontiguousarray(value).tobytes())) for key, value in data.items()}
            audit.require('identity/input_arrays', result.get('input_arrays') == expected_inputs)
        references = set()
        trace = restore_trace(encoded, parameters, references)
        audit.require('trace/arms', set(trace) == set(DIM) if complete else set(trace) <= set(DIM))
        expected_params = {'body0_'+key for key in base.initial_parameters(seed)[0]} | {'reservoir_B'}
        expected_params.update(prefix+arm for arm in DIM for prefix in ('mean_', 'scale_', 'prior_', 'head_'))
        nontrace = set(parameters)-references
        audit.require('schema/parameters', nontrace == expected_params if complete else nontrace <= expected_params,
                      dict(unexpected=sorted(nontrace-expected_params), missing=sorted(expected_params-nontrace)))
        expected_outputs = {split+'_'+kind for split in ('fit', 'development') for kind in ('x', 'y', 'ids')}
        expected_outputs.update(g+'_'+s+'_history' for g in ('hcsn', 'reservoir') for s in ('fit', 'development'))
        expected_outputs.update(a+'_'+s+'_logits' for a in DIM for s in ('fit', 'development'))
        audit.require('schema/outputs', set(outputs) == expected_outputs if complete else set(outputs) <= expected_outputs)
        audit.section('initialization_histories', initial_and_histories, seed, parameters, outputs, result, data, complete)
        audit.section('standardizers_priors', standardizers, parameters, outputs, data, complete)
        predicted = audit.section('predictions', predictions, parameters, outputs, result, data, complete)
        report['recomputed_metrics'] = predicted['recomputed'] if predicted else {}
        for arm in DIM:
            if arm in trace:
                audit.section(arm, newton_arm, arm, trace[arm], parameters, outputs, data, spec['frozen_ce'])
        audit.section('nested_fit_objectives', nested_objectives, parameters, outputs, trace, data)
        audit.section('durations', durations, result, complete)
        audit.require('protocol/no_body_bp', result['body_bp_calls'] == 0)
        audit.require('protocol/trace_encoding', result['trace_encoding'] == spec['recording']['dense_optimizer_arrays'])
        if complete:
            audit.require('protocol/optimizer_status', result['optimizer_status'] == {key: value.get('status') for key, value in trace.items()})
            audit.require('protocol/metrics_arms', set(result['metrics']) == set(DIM))
            for arm in DIM:
                audit.require('protocol/'+arm+'/splits', set(result['metrics'][arm]) == {'fit', 'development'})
            audit.require('protocol/endpoint_lock', result.get('all_fit_endpoints_locked_before_development') is True)
            audit.require('protocol/parameter_sizes', result['parameters'] == dict(frozen_body=72, frozen_reservoir_matrix=30,
                          learned_heads={arm: (width+1)*10 for arm, width in DIM.items()}))
            for split, rows in (('fit', 128), ('development', 256)):
                work = result['work']['hcsn_'+split+'_history']
                audit.require('work/'+split, work['timesteps'] == rows*8 and work['population_linear_solves'] == rows*24
                              and work['completed_rows'] == rows and work['attempted_rows'] == rows)
        report['dense_trace_arrays_restored'] = len(references)
        report['eligible_for_complete_aggregate'] = complete and not audit.errors
    except Exception as error:
        audit.errors.append(dict(check='archive_processing', exception=type(error).__name__, detail=str(error)))
        if report['status'] == 'missing':
            report['status'] = 'unreadable'
    report['audit'] = audit.report()
    return report


def run(results):
    raw = (HERE/'PROTOCOL.json').read_bytes()
    spec = strict_json(raw)
    if sha(raw) != PROTOCOL_SHA or spec['status'] != 'sealed_before_new_fitting':
        raise ValueError('local protocol is not the explicitly pinned sealed protocol')
    if tuple(spec['seeds']) != SEEDS or [(a['name'], a['features'], a['head_parameters']) for a in spec['arms']] != [
            (arm, width, (width+1)*10) for arm, width in DIM.items()]:
        raise ValueError('fixed five-seed/five-arm contract differs')
    data_raw, manifest_raw = (PILOT/'data/DATA.npz').read_bytes(), (PILOT/'data/DATA_MANIFEST.json').read_bytes()
    if sha(data_raw) != base.DATA_SHA or sha(manifest_raw) != base.MANIFEST_SHA:
        raise ValueError('pinned original data identity differs')
    data, manifest = numeric_npz(data_raw), strict_json(manifest_raw)
    reports = [audit_seed(results/('HISTORY_SEED_'+str(seed)+'.zip'), seed, spec, data, manifest) for seed in SEEDS]
    aggregate = base.aggregate(reports, list(DIM))
    aggregate['primary_equal_dimension_comparison'] = dict(left='hcsn_history48', right='reservoir_history48',
        features_each=48, head_parameters_each=490,
        paired=aggregate['paired_differences']['hcsn_history48 minus reservoir_history48'])
    return dict(schema='hepta.hcsn.fixed-H.history-probe-audit.v1', created_utc=datetime.now(timezone.utc).isoformat(),
        auditor_sha256=sha(Path(__file__).read_bytes()), base_auditor_sha256=BASE_SHA,
        protocol_sha256=PROTOCOL_SHA, runner_sha256=RUNNER_SHA, frozen_commit=COMMIT, bundle_sha256=BUNDLE_SHA,
        data_sha256=base.DATA_SHA, data_manifest_sha256=base.MANIFEST_SHA,
        local_scientific_sources_match={name: (HERE.parent/name).is_file() and sha((HERE.parent/name).read_bytes()) == digest
                                        for name, digest in SOURCES.items()},
        tolerances=dict(default_absolute=base.ATOL, default_relative=base.RTOL, scaled_linear_residual=1e-10),
        status_counts=dict(Counter(report['status'] for report in reports)), seeds=reports, aggregate=aggregate,
        scope=dict(fitting_performed=False, physics_replayed=False, bp_replayed=False,
                   hcsn='all history values conditional on retained features; source hashes are not execution attestation',
                   reservoir='fixed eight-step recurrence independently recomputed without fitting',
                   newton='independent logaddexp CE, gradients, Kronecker Hessian and solve residuals; no optimization',
                   trace='strict path/shape/dtype-bound lossless matrix references',
                   nested='fit penalized objective only; stationary error bounded by squared gradient norm over 2*lambda',
                   timing='durations and recorded lock order do not independently attest execution order',
                   partial='incomplete and failed seeds retained; no missing-seed imputation'),
        interpretation=spec['interpretation']+[
            'Mean/std and paired differences are descriptive; incomplete five-seed summaries are labeled.',
            'CE gradient stationarity and Hessian solve residuals are checked; this protocol has no ridge arm.',
            'Raw input40 has no seed-dependent representation or initialization; its repeated seeds are execution replicates.',
            'Nested fit optima do not guarantee improved development CE, accuracy, or unregularized fit CE.'])


def self_check():
    arrays, encoded = {}, {}
    for arm, width in DIM.items():
        key = 'trace__'+arm+'__states__0__weights'
        arrays[key] = np.arange((width+1)*10, dtype=np.float64).reshape(width+1, 10)/100
        encoded[arm] = dict(states=[dict(weights=dict(npz='PARAMETERS.npz', key=key,
                                  shape=[width+1, 10], dtype='float64'))])
    references = set()
    restored = restore_trace(encoded, arrays, references)
    if references != set(arrays) or any(not np.array_equal(restored[arm]['states'][0]['weights'],
        arrays['trace__'+arm+'__states__0__weights']) for arm in DIM):
        raise AssertionError('matrix restoration failed')
    bad = json.loads(json.dumps(encoded))
    bad['hcsn_history48']['states'][0]['weights']['key'] = 'trace__reservoir_history48__states__0__weights'
    try:
        restore_trace(bad, arrays, set())
    except ValueError:
        pass
    else:
        raise AssertionError('cross-arm reference alias accepted')
    for i in range(128):
        arrays['parser_extra_'+str(i)] = np.array([i], dtype=np.int64)
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, 'w') as archive:
        for key, value in arrays.items():
            entry = io.BytesIO()
            np.save(entry, value, allow_pickle=False)
            archive.writestr(key+'.npy', entry.getvalue())
    decoded = numeric_npz(buffer.getvalue())
    if any(not np.array_equal(decoded[key], value) for key, value in arrays.items()):
        raise AssertionError('NPZ identity changed')
    return dict(status='passed', matrix_shapes={arm: [width+1, 10] for arm, width in DIM.items()},
                reference_roundtrip=True, cross_arm_alias_rejected=True, npz_roundtrip=True, npz_entries_checked=len(arrays),
                real_data_read=False, physics_replayed=False, fitting_performed=False, bp_replayed=False)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--results', type=Path, default=HERE/'results')
    parser.add_argument('--output', type=Path)
    parser.add_argument('--self-check', action='store_true')
    args = parser.parse_args()
    if args.self_check:
        print(json.dumps(self_check(), indent=2))
    else:
        if args.output is None:
            raise ValueError('a fresh output path is required')
        result = run(args.results)
        with args.output.open('x') as stream:
            json.dump(result, stream, indent=2, allow_nan=False)
            stream.write('\n')
        print(json.dumps(dict(status_counts=result['status_counts'],
                              verified_complete_seeds=result['aggregate']['verified_complete_seeds'],
                              complete=result['aggregate']['complete_five_seed_aggregate'])))
