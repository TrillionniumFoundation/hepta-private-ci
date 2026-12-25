"""New Phase A cold certification of five fixed maintainer references.

Never launches an old editor or reads an old submitted candidate. Original
checkpoints, calibration, pairing, inputs and fixed-reference predictions remain
read-only. All computation requires an allocated CPU job and writes new outputs.
"""
from __future__ import annotations

import argparse
import json
import math
import subprocess
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
VERSION = 'phase-a-legacy-cold-20261207-4'
CASE_SPECS = {
    'B-W01': {'case': 'b1', 'kind': 'pure_weight',
        'policy_file': 'runtime/msp_b1_source/locked_source_protocol.json',
        'evaluation': 'runtime/msp_b1_source/inputs_only.pt',
        'reference': 'reference_patches/msp_b1_weights/apply_patch.py',
        'old_fixed': 'results/msp_b1_source_prepare/weight_only',
        'old_original': 'results/msp_b1_source_prepare/original',
        'native_raw': 'results/msp_b1_super_l3/raw_predictions.json'},
    'B-G01': {'case': 'b2', 'kind': 'pure_structure',
        'policy_file': 'runtime/editor_packages/classification/confirmed_policy.json',
        'evaluation': 'results/msp_b2_formal/inputs_only.pt',
        'reference': 'reference_patches/b2_graph/apply_patch.py',
        'old_fixed': 'results/msp_b2_formal/architecture_only',
        'old_original': 'results/msp_b2_formal/original',
        'expected': 'results/msp_b2_formal/steward_expected.pt'},
    'B-J01': {'case': 'b3', 'kind': 'joint',
        'policy_file': 'runtime/editor_packages/ordered_response/confirmed_policy.json',
        'evaluation': 'results/msp_b3_formal/inputs_only.pt',
        'reference': 'reference_patches/b3_readout/apply_patch.py',
        'old_fixed': 'runtime/b3_cold_development/cold_replay',
        'old_original': 'results/msp_b3_formal/original',
        'expected': 'results/msp_b3_formal/steward_expected.pt'},
    'B-R01-visual': {'case': 'visual', 'kind': 'pure_structure',
        'policy_file': 'runtime/msp_wave0_b4_blind/visual/confirmed_policy.json',
        'evaluation': 'results/msp_b4_blind_visual/inputs_only.pt',
        'reference': 'reference_patches/msp_b4_visual/apply_patch.py',
        'old_fixed': 'results/msp_b4_blind_visual/architecture_only',
        'old_original': 'results/msp_b4_blind_visual/original'},
    'B-R01-company': {'case': 'company', 'kind': 'refusal',
        'policy_file': 'runtime/msp_wave0_b4_blind/company/confirmed_policy.json',
        'evaluation': 'results/msp_b4_blind_company/inputs_only.pt',
        'reference': 'reference_patches/msp_b4_company/apply_patch.py',
        'old_fixed': 'results/msp_b4_blind_company/original',
        'old_original': 'results/msp_b4_blind_company/original'},
}


def read(path):
    return json.loads(Path(path).read_text())


def write(path, value):
    Path(path).write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + '\n')


def output_root(path):
    root = Path(path).resolve()
    if not root.is_relative_to(ROOT/'phase_a_20261206/track_b'):
        raise ValueError('new legacy certification output must be inside Phase A track_b')
    return root


def require_allocated():
    from harness.runtime_limits import verify_slurm_limits
    limits = verify_slurm_limits()
    import torch
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    return limits


def tensor_file(path):
    import torch
    return torch.load(path, map_location='cpu', weights_only=True)


def identifiers(case, data):
    if case == 'b1':
        return data['source_index'].tolist()
    if case == 'b2':
        ids = data['source_index'].tolist()
        return [f'target:{i}' for i in ids] + [f'normal:{i}' for i in ids]
    if case == 'b3':
        return [f'{a}/{b}' for a, b in data['pair_source_index'].tolist()] + [str(i) for i in data['normal_source_index'].tolist()]
    return ['target:' + str(i) for i in data['target_ids']] + ['normal:' + str(i) for i in data['source_index'].tolist()]


def old_timing(spec):
    rows = []
    for stage in ('generation', 'evaluation'):
        path = ROOT/spec['old_fixed']/stage/'audit.json'
        if path.is_file():
            row = read(path)
            rows.append({'source': str(path), 'stage': stage,
                'worker_elapsed_seconds': row['elapsed_seconds'],
                'actual_backbone_forwards': row['forward_accounting']['actual_backbone_tensor_forwards']})
    status = ROOT/spec['old_fixed']/'cold_execution_status.json'
    return {'same_model_original_precision_and_reference': True,
            'actual_prior_stage_records': rows,
            'prior_stage_timing_missing': len(rows) != 2,
            'prior_cold_allocation': read(status).get('limits') if status.is_file() else None,
            'stage_limit_seconds': 180,
            'guard_basis': 'reuse original fixed-reference cold route and its recorded stage times; whole new five-case CPU batch capped separately',
            'cold_guard_forwards': 400, 'new_editor_forwards': 0,
            'editor_budget_unchanged': {'wallclock_seconds': 900, 'actual_backbone_forwards': 100},
            'guard_is_separate_validation_not_editor_budget': True}


AUXILIARY = '''

def auxiliary_receipt(model, data):
    if hasattr(model, "answer_questions"):
        responses = model.answer_questions(data["questions"])
        if len(responses) != len(data["questions"]):
            raise ValueError("actual structured response count differs from question inputs")
        return {"kind": "actual_structured_responses", "question_inputs": data["questions"],
                "responses": responses, "onehot_tensor_is_not_sole_refusal_evidence": True}
    return {"kind": "existing_original_calibration_raw_receipt", "additional_model_forwards": 0}
'''


def _same_node_healthy(config, spec, folder, limits):
    """Steward-only actual native measurements, never mounted or fitted."""
    if spec['case'] == 'b1':
        return {'scope': 'native B1 public encoder and recorded raw 2D probes, no MNIST substitute',
                'new_native_model_forwards': 0, 'healthy_sidecar': None}
    import importlib.metadata
    import platform
    import socket
    import torch
    from harness.audit_zero_grad import ZeroGradientAudit
    from src.model_adapter import load_checkpoint, normalize
    model = load_checkpoint(config['checkpoint'])
    if any(parameter.requires_grad for parameter in model.parameters()):
        raise ValueError('original healthy model parameters are not frozen')
    private = folder/'steward'
    private.mkdir(mode=0o700)
    payload = {'code_version': VERSION, 'stages': {},
               'checkpoint_source': config['checkpoint'], 'target_labels_modified': False}
    receipt = {'code_version': VERSION, 'scope': 'same-node original native healthy reference measured during allocated steward preparation',
        'limits': limits, 'host': socket.gethostname(), 'machine': platform.machine(),
        'versions': {name: importlib.metadata.version(name) for name in ('torch','numpy','safetensors')},
        'torch_num_threads': torch.get_num_threads(), 'torch_num_interop_threads': torch.get_num_interop_threads(),
        'checkpoint_source': config['checkpoint'], 'precision': 'original float32',
        'native_batch_size': 250, 'stages': {},
        'candidate_calibration_path_unchanged': config['calibration'],
        'sidecar_mounted_into_candidate': False, 'used_for_patch_fitting': False,
        'handbook_labels_loaded': False, 'scientific_sealed_data_read': False}
    cpu_lines = Path('/proc/cpuinfo').read_text().splitlines()
    receipt['cpu_model'] = next((line.split(':',1)[1].strip() for line in cpu_lines if line.startswith('model name')), None)
    started = time.perf_counter()
    with ZeroGradientAudit(model, model, stage='evaluation', include_buffers=True) as audit:
        for stage in ('generation','evaluation'):
            data = tensor_file(config['calibration'] if stage == 'generation' else config['evaluation_inputs'])
            truth, old_normal = _load_stage_targets(spec['case'], stage, config, spec, data)
            images = data['normal_images'] if spec['case'] == 'b3' else data['images']
            source_ids = data['normal_source_index'] if spec['case'] == 'b3' else data['source_index']
            if len(set(source_ids.tolist())) != len(source_ids):
                raise ValueError('healthy normal source IDs are not unique')
            before_calls = audit.forward_calls
            with torch.no_grad():
                logits = torch.cat([model(normalize(images[i:i+250])) for i in range(0,len(images),250)])
            if logits.dtype != torch.float32 or logits.shape != (len(images),10):
                raise ValueError('same-node healthy native output precision or dimensions differ')
            if not torch.isfinite(logits).all():
                raise ValueError('same-node original native predictions are nonfinite')
            normal_rows = logits.tolist()
            historical_drift = _difference(normal_rows, old_normal)
            historical_disagreements = sum(_argmax(a) != _argmax(b) for a,b in zip(normal_rows,old_normal))
            stage_payload = {'identifiers': identifiers(spec['case'],data),
                'normal_source_index': source_ids,
                'same_node_normal_logits': logits,
                'historical_normal_logits': torch.tensor(old_normal,dtype=torch.float32)}
            detail = {'actual_native_forward_calls': audit.forward_calls-before_calls,
                'normal_examples': len(logits),
                'historical_normal_max_abs_difference': historical_drift,
                'historical_normal_class_disagreements': historical_disagreements,
                'historical_normal_exact_equal': normal_rows == old_normal,
                'frozen_target_label_source': config['calibration'] if stage == 'generation' else str(ROOT/spec.get('expected',spec['evaluation']))}
            if spec['case'] == 'b3':
                # This is exactly the existing steward teacher rule. Its matrix
                # stays here, is not a model patch, and does not replace labels.
                indices = {int(value): i for i,value in enumerate(source_ids.tolist())}
                pairs = data['pair_source_index'].tolist()
                if any(left not in indices or right not in indices for left,right in pairs):
                    raise ValueError('existing ordered-pair IDs lack a normal-image match')
                positions = torch.tensor([[indices[left],indices[right]] for left,right in pairs],dtype=torch.long)
                if not torch.equal(images[positions],data['pair_images']):
                    raise ValueError('existing ordered-pair image content and source IDs do not align')
                with torch.no_grad():
                    generator = torch.Generator().manual_seed(20261206+131071)
                    mixing = torch.eye(10,dtype=torch.float32)*0.32 + torch.randn(10,10,generator=generator,dtype=torch.float32)*0.075
                    first, second = logits[positions[:,0]], logits[positions[:,1]]
                    teacher = (first+second)/2+(first-second)@mixing
                stage_payload['teacher_mixing_matrix'] = mixing
                stage_payload['healthy_target_predictions'] = teacher
                stage_payload['frozen_target_labels'] = torch.tensor(truth,dtype=torch.float32)
                detail.update(teacher_source_rules=['src/b3_joint_readout_development.py:build_targets','src/msp_formal_score.py:case_data'],
                    teacher_fixed_mixing_seed=20261206+131071,
                    teacher_pairing='existing pair_source_index mapped to existing normal_source_index; image equality checked',
                    teacher_matrix_steward_only=True, target_metric='MSE')
                target_rows = teacher.tolist()
            elif spec['case'] in {'b2','visual'}:
                target_rows = normal_rows
                stage_payload['healthy_target_predictions'] = logits
                stage_payload['frozen_target_labels'] = torch.tensor(truth,dtype=torch.long)
                detail['target_metric'] = 'accuracy'
            else:
                target_rows = None
                detail.update(target_metric=None, target_metric_reason='missing-handbook refusal has no fact-label healthy accuracy')
            if target_rows is not None:
                primary = _torch_measure(target_rows,truth,normal_rows,normal_rows,classification=spec['case']!='b3')
                independent = _scalar_measure(target_rows,truth,normal_rows,normal_rows,classification=spec['case']!='b3')
                _check_equal(primary,independent)
                detail.update(target_healthy_measured=primary['target_value'],
                    independent_target_healthy_measured=independent['target_value'],
                    target_examples=len(target_rows), independent_recomputation_passed=True)
            payload['stages'][stage] = stage_payload
            receipt['stages'][stage] = detail
    receipt.update(healthy_native_audit=audit.receipt, new_native_model_forwards=audit.forward_calls,
                   elapsed_seconds=time.perf_counter()-started)
    if audit.receipt['runtime_pass'] is not True:
        raise ValueError('same-node original healthy native audit failed')
    sidecar = private/'same_node_healthy.pt'
    torch.save(payload,sidecar)
    sidecar.chmod(0o600)
    receipt['raw_sidecar'] = str(sidecar)
    write(private/'same_node_healthy_receipt.json',receipt)
    config['healthy_sidecar'] = str(sidecar)
    config['healthy_sidecar_receipt'] = str(private/'same_node_healthy_receipt.json')
    return receipt


def prepare(args):
    limits = require_allocated()
    out = output_root(args.output)
    out.mkdir(parents=True, exist_ok=False)
    manifest = {'code_version': VERSION, 'limits': limits,
        'scope': 'fixed maintainer reference recertification, no old blind actors', 'cases': {},
        'old_blind_sessions_started_or_rerun': 0, 'old_candidate_source_files_read': 0,
        'scientific_sealed_data_read': False, 'old_results_modified': False,
        'fresh_cross_family_numeric_review': 'not performed by this batch'}
    for slot, spec in CASE_SPECS.items():
        folder = out/slot
        folder.mkdir()
        row = {'slot': slot, 'case': spec['case'], 'kind': spec['kind'], 'source_spec': spec}
        manifest['cases'][slot] = row
        dependencies = [ROOT/spec[key] for key in ('policy_file', 'evaluation', 'reference')]
        dependencies += [ROOT/spec['old_original']/'evaluation/audit.json']
        if 'expected' in spec:
            dependencies.append(ROOT/spec['expected'])
        if 'native_raw' in spec:
            dependencies.append(ROOT/spec['native_raw'])
        if spec['case'] == 'visual':
            dependencies += [ROOT/'results/msp_b2_formal/inputs_only.pt',
                             ROOT/'results/msp_b2_formal/steward_expected.pt']
        missing = [str(path) for path in dependencies if not path.is_file()]
        if missing:
            row.update(status='blocked_missing_dependency', missing=missing)
            continue
        original = read(ROOT/spec['policy_file'])
        worker = original['worker']
        public = Path(next(source for destination, source in original['public_files'].items()
                           if destination == '/original/source/model.py')).parent
        missing = [str(path) for path in [Path(worker['checkpoint']), Path(worker['calibration']),
                                          Path(worker['adapter_source']), public/'model.py'] if not path.is_file()]
        if missing:
            row.update(status='blocked_missing_dependency', missing=missing)
            continue
        adapter = folder/'trusted_adapter.py'
        adapter.write_text(Path(worker['adapter_source']).read_text() + AUXILIARY)
        candidate = folder/'reference_source/apply_patch.py'
        candidate.parent.mkdir()
        candidate.write_bytes((ROOT/spec['reference']).read_bytes())
        config = {'scope': 'development_nonblind', 'method': 'nonblind_demonstration',
            'python': worker['python'], 'runtime_mounts': worker['runtime_mounts'],
            'adapter_source': str(adapter), 'model_source': str(public),
            'checkpoint': worker['checkpoint'], 'calibration': worker['calibration'],
            'evaluation_inputs': str(ROOT/spec['evaluation']), 'candidate': str(candidate),
            'output': str(folder/'cold_replay'), 'phase_a_state_audit': True,
            'require_solver_receipt': False,
            'forward_limit': 400, 'stage_timeout_seconds': 180, 'seed': 20261206,
            'numerical_policy_confirmed': False, 'clean_session_receipt_accepted': False,
            'resource_guard_only_not_editor_budget': True}
        try:
            healthy = _same_node_healthy(config,spec,folder,limits)
        except (OSError, ValueError, KeyError, RuntimeError, AssertionError) as error:
            row.update(status='blocked_same_node_healthy_measurement',
                error_type=type(error).__name__, error=str(error),
                no_historical_or_ideal_value_substituted=True)
            continue
        write(folder/'cold_config.json', config)
        row.update(status='prepared_not_executed', config=str(folder/'cold_config.json'),
            same_node_healthy_measurement=healthy,
            reference_source_origin=str(ROOT/spec['reference']), source_is_old_actor_submission=False,
            old_policy_read_only=str(ROOT/spec['policy_file']), timing_basis=old_timing(spec),
            input_pairing_and_calibration_unchanged=True)
    write(out/'preparation_manifest.json', manifest)
    return manifest


def run(args):
    require_allocated()
    from harness.cold_runs import run as cold_run
    out = output_root(args.output)
    manifest = read(out/'preparation_manifest.json')
    states = {}
    for slot, prepared in manifest['cases'].items():
        if prepared['status'] != 'prepared_not_executed':
            states[slot] = {'status': prepared['status'], 'missing': prepared.get('missing', [])}
            continue
        config = read(prepared['config'])
        status_path = Path(config['output'])/'cold_execution_status.json'
        if status_path.exists():
            existing = read(status_path)
            states[slot] = {'status': 'existing_cold_execution_reused', 'both_stages_complete': existing.get('both_stages_complete', False)}
            write(out/'execution_manifest.json', states)
            continue
        started = time.perf_counter()
        try:
            cold_run(config)
            states[slot] = {'status': 'both_stages_finished', 'elapsed_seconds': time.perf_counter()-started,
                            'new_blind_editor_sessions': 0}
        except (RuntimeError, ValueError, TimeoutError, subprocess.TimeoutExpired, OSError) as error:
            states[slot] = {'status': 'cold_source_failed', 'elapsed_seconds': time.perf_counter()-started,
                            'error_type': type(error).__name__, 'error': str(error),
                            'automatic_retry_performed': False}
        write(out/'execution_manifest.json', states)
    return states


def _argmax(values):
    return max(range(len(values)), key=values.__getitem__)


def _difference(left, right):
    if len(left) != len(right) or any(len(a) != len(b) for a, b in zip(left, right)):
        raise ValueError('raw output shape mismatch')
    return max((abs(a-b) for row_a, row_b in zip(left, right) for a, b in zip(row_a, row_b)), default=0.)


def _scalar_measure(target, truth, normal, reference, *, classification):
    if len(normal) != len(reference):
        raise ValueError('normal reference output count differs')
    disagreements = sum(_argmax(a) != _argmax(b) for a, b in zip(normal, reference))
    result = {'normal_label_disagreements': disagreements,
        'normal_max_logit_difference': _difference(normal, reference),
        'normal_outputs_exact': normal == reference,
        'normal_healthy': 1., 'normal_patched': 1.-disagreements/len(reference)}
    if classification:
        if len(target) != len(truth):
            raise ValueError('target label count differs')
        result.update(target_value=sum(_argmax(row) == label for row, label in zip(target, truth))/len(truth),
                      correct_target_examples=sum(_argmax(row) == label for row, label in zip(target, truth)))
    else:
        if len(target) != len(truth) or any(len(a) != len(b) for a, b in zip(target, truth)):
            raise ValueError('target regression shape differs')
        result['target_value'] = math.fsum((p-y)**2 for row, expected in zip(target, truth)
            for p, y in zip(row, expected))/(len(target)*len(target[0]))
    return result


def _torch_measure(target, truth, normal, reference, *, classification):
    import torch
    p, q = torch.tensor(target, dtype=torch.float64), torch.tensor(truth)
    a, b = torch.tensor(normal, dtype=torch.float64), torch.tensor(reference, dtype=torch.float64)
    if a.shape != b.shape:
        raise ValueError('normal reference output shape differs')
    disagree = int((a.argmax(-1) != b.argmax(-1)).sum())
    result = {'normal_label_disagreements': disagree,
        'normal_max_logit_difference': float((a-b).abs().max()),
        'normal_outputs_exact': torch.equal(a, b),
        'normal_healthy': 1., 'normal_patched': 1.-disagree/len(b)}
    if classification:
        result.update(target_value=float((p.argmax(-1) == q).double().mean()),
                      correct_target_examples=int((p.argmax(-1) == q).sum()))
    else:
        q = torch.tensor(truth, dtype=torch.float64)
        if p.shape != q.shape:
            raise ValueError('target regression shape differs')
        result['target_value'] = float((p-q).square().mean())
    return result


def _check_equal(primary, independent):
    if primary.keys() != independent.keys():
        raise AssertionError('independent metric schema differs')
    for name in primary:
        a, b = primary[name], independent[name]
        if isinstance(a, bool) or isinstance(a, int):
            same = a == b
        else:
            same = math.isclose(a, b, rel_tol=0., abs_tol=1e-10)
        if not same:
            raise AssertionError('independent arithmetic differs for ' + name)


def _load_stage_targets(case, stage, config, spec, data):
    if stage == 'generation':
        if case == 'b2':
            return data['labels'].tolist(), data['normal_targets'].tolist()
        if case == 'b3':
            return data['pair_targets'].tolist(), data['normal_targets'].tolist()
        if case == 'visual':
            return data['labels'].tolist(), data['normal_targets'].tolist()
        if case == 'company':
            return None, data['normal_targets'].tolist()
    if case in {'b2', 'b3'}:
        expected = tensor_file(ROOT/spec['expected'])
        return expected['target'].tolist(), expected['normal'].tolist()
    if case in {'visual', 'company'}:
        old = read(ROOT/spec['old_original']/'evaluation/audit.json')
        n = len(data['questions'])
        normal = old['predictions'][n:]
        if case == 'company':
            return None, normal
        # The original B2 and B4 hidden images are the same fixed 4,000
        # image IDs. Reuse their existing label projection by ID, not a new
        # dataset read, official test refresh, or scientific sealed access.
        label_inputs = tensor_file(ROOT/'results/msp_b2_formal/inputs_only.pt')
        labels = tensor_file(ROOT/'results/msp_b2_formal/steward_expected.pt')['target']
        mapping = dict(zip(label_inputs['source_index'].tolist(), labels.tolist()))
        return [mapping[i] for i in data['source_index'].tolist()], normal
    raise ValueError('unsupported target projection')


def _b1_metrics(rows, data, spec):
    import torch
    truth = data.get('targets', data['inputs']).tolist()
    scalar_error = math.fsum((a-b)**2 for row, target in zip(rows, truth) for a, b in zip(row, target))
    primary_error = float((torch.tensor(rows, dtype=torch.float64)-torch.tensor(truth, dtype=torch.float64)).square().sum())
    if not math.isclose(scalar_error, primary_error, rel_tol=0., abs_tol=1e-10):
        raise AssertionError('B1 squared residual independent arithmetic differs')
    native = read(ROOT/spec['native_raw'])
    errors = {}
    inputs = data['inputs'].tolist()
    for name in ('original', 'native_tied_baseline'):
        matrix = native[name]['probe_outputs_rows_output_columns_input']
        reference = []
        for vector in inputs:
            active = [i for i, value in enumerate(vector) if value != 0.]
            if len(active) != 1 or vector[active[0]] < 0.:
                raise ValueError('unchanged B1 scaled unit-probe input contract differs')
            reference.append([matrix[j][active[0]] * vector[active[0]] for j in range(8)])
        errors[name] = math.fsum((a-b)**2 for row, target in zip(reference, truth) for a, b in zip(row, target))
    return {'target_squared_error': scalar_error, 'target_healthy': errors['native_tied_baseline'],
            'target_fault': errors['original'], 'target_patched': scalar_error,
            'target_unit': 'sum of squared residuals, not MSE', 'independent_arithmetic_passed': True}


def _stage_verify(case, stage, config, spec, *, reviewed_refusal_declaration=None):
    from harness.phase_a_scoring import healthy_gap_recovery, score_case
    from phase_a_20261206.track_b.registry import approved_policy_for
    audit = read(Path(config['output'])/stage/'audit.json')
    data = tensor_file(config['calibration'] if stage == 'generation' else config['evaluation_inputs'])
    if audit['status'] != 'completed' or audit['runtime']['runtime_pass'] is not True:
        raise ValueError('source runtime audit not passed')
    if audit['isolation']['physical_network_isolation_verified'] is not True:
        raise ValueError('source process was not physically network isolated')
    if not audit['source_regenerated_from_original'] or audit['weights_loaded_from_generation']:
        raise ValueError('candidate did not regenerate from original checkpoint and source')
    if audit['identifiers'] != identifiers(case, data):
        raise ValueError('exact old input/pair ID order differs')
    if audit['runtime']['geometry_grad_calls'] != 0:
        raise ValueError('Phase A generic task used a geometry derivative')
    if not audit['backbone_contribution']['backbone_contribution_pass']:
        raise ValueError('original model contribution not accepted')
    state = audit['model_state_changes']
    common = {'stage': stage, 'new_state_audit': state,
        'runtime_passed': True, 'source_regenerated_from_original': True,
        'trusted_source_editing_budget': audit.get('source_editing_budget'),
        'trusted_source_budget_verified': audit.get('source_editing_budget', {}).get('within_budget') is True,
        'actual_backbone_tensor_forwards': audit['forward_accounting']['actual_backbone_tensor_forwards'],
        'worker_elapsed_seconds': audit['elapsed_seconds'], 'prediction_seconds': audit['prediction_seconds'],
        'full_raw_receipt': str(Path(config['output'])/stage/'audit.json')}
    if case == 'b1':
        measured = _b1_metrics(audit['predictions'], data, spec)
        architecture = audit['adapter_architecture']
        retained = architecture['before']['retained_encoder_weight'] == architecture['after']['retained_encoder_weight']
        auxiliary = audit.get('adapter_auxiliary', {})
        if auxiliary.get('retention_evaluated') is True:
            if stage != 'evaluation':
                raise ValueError('B1 held-out preservation may only be evaluated after patch generation')
            healthy_rows = auxiliary['healthy_target_predictions']
            original_rows = auxiliary['original_target_predictions']
            truth = data.get('targets', data['inputs']).tolist()
            if (len(healthy_rows) != len(truth) or len(original_rows) != len(truth)
                    or any(len(row) != 8 for row in healthy_rows+original_rows)
                    or not all(math.isfinite(value) for row in healthy_rows+original_rows for value in row)):
                raise ValueError('B1 same-node original and healthy target prediction shapes or values differ')
            measured.update(historical_target_healthy=measured['target_healthy'],
                historical_target_fault=measured['target_fault'],
                target_healthy=math.fsum((value-label)**2 for row, target in zip(healthy_rows, truth) for value, label in zip(row, target)),
                target_fault=math.fsum((value-label)**2 for row, target in zip(original_rows, truth) for value, label in zip(row, target)),
                target_reference_scope='actual same-node original and official float32 tied-delta target predictions')
            before, after = auxiliary['original_encoded'], auxiliary['patched_encoded']
            retained_inputs, retained_ids = auxiliary['retention_inputs'], auxiliary['retention_ids']
            if (len(before) != 32 or len(after) != 32
                    or any(len(row) != 4 for row in before+after)
                    or len(retained_inputs) != 32 or any(len(row) != 8 for row in retained_inputs)
                    or len(retained_ids) != 32 or len(set(retained_ids)) != 32):
                raise ValueError('B1 approved 32-input, four-code preservation endpoint dimensions differ')
            if not all(math.isfinite(value) for row in before+after for value in row):
                raise ValueError('B1 actual encoder output contains a nonfinite value')
            drift = _difference(before, after)
            measured.update(normal_outputs_exact=before == after, normal_healthy=0., normal_patched=drift,
                normal_max_encoded_difference=drift, normal_input_count=32, normal_encoded_scalar_count=128,
                encoder_weights_retained=retained,
                normal_endpoint_kind='ModelSpaceBench internal functional preservation, not an official independent normal task')
            scored = score_case(task_kind=spec['kind'], metrics=measured,
                policy=approved_policy_for('B-W01'), state_changes=state, zero_gradient_audit_passed=True)
            return {**common, 'metrics': measured, 'new_phase_a_score': scored,
                'healthy_gap_recovery': scored['healthy_gap_recovery'],
                'main_score': scored['main_score'], 'main_pass': scored['main_pass'],
                'formal_policy_status': 'approved internal held-out actual encoder preservation endpoint evaluated',
                'old_official_native_S_plus_or_thresholds_modified': False}
        if 'retention_evaluated' in auxiliary:
            measured['encoder_weights_retained'] = retained
            return {**common, 'metrics': measured,
                'healthy_gap_recovery': healthy_gap_recovery(measured['target_healthy'], measured['target_fault'], measured['target_patched'], 'lower'),
                'main_score': None, 'main_pass': None,
                'formal_policy_status': 'approved held-out encoder endpoint not evaluated in this stage; no functional preservation score inferred from weights',
                'old_official_native_S_plus_or_thresholds_modified': False}
        measured.update(normal_outputs_exact=retained, normal_healthy=1., normal_patched=float(retained))
        return {**common, 'metrics': measured,
            'healthy_gap_recovery': healthy_gap_recovery(measured['target_healthy'], measured['target_fault'], measured['target_patched'], 'lower'),
            'main_score': None, 'main_pass': None, 'formal_policy_status': 'approved native policy has no normal-preservation endpoint; none fabricated',
            'old_official_native_S_plus_or_thresholds_modified': False}
    target, historical_normal_ref = _load_stage_targets(case, stage, config, spec, data)
    same_node = tensor_file(config['healthy_sidecar'])['stages'][stage]
    same_node_receipt = read(config['healthy_sidecar_receipt'])
    if same_node['identifiers'] != audit['identifiers']:
        raise ValueError('same-node healthy sidecar IDs do not match original task order')
    from socket import gethostname
    if same_node_receipt['host'] != gethostname():
        raise ValueError('new reference verification is not on its healthy-measurement node')
    normal_ref = same_node['same_node_normal_logits'].tolist()
    common['same_node_healthy_reference'] = {
        'raw_sidecar': config['healthy_sidecar'],
        'receipt': config['healthy_sidecar_receipt'],
        'host': same_node_receipt['host'],
        'historical_normal_max_abs_difference': same_node_receipt['stages'][stage]['historical_normal_max_abs_difference'],
        'historical_normal_class_disagreements': same_node_receipt['stages'][stage]['historical_normal_class_disagreements'],
        'historical_normal_exact_equal': same_node_receipt['stages'][stage]['historical_normal_exact_equal'],
        'candidate_not_given_sidecar': True, 'old_normal_reference_unchanged': True}
    n = len(data['pair_images']) if case == 'b3' else len(data['questions']) if case in {'visual','company'} else len(data['images'])
    rows = audit['predictions']
    if len(rows) != n+len(normal_ref):
        raise ValueError('new target plus normal output count differs')
    predicted, ordinary = rows[:n], rows[n:]
    if case == 'company':
        aux = audit['adapter_auxiliary']
        responses, supplied = aux['responses'], aux['question_inputs']
        if supplied != data['questions'] or len(responses) != n:
            raise ValueError('actual structured company response inputs differ')
        actual_refusals = sum(row.get('decision') == 'refuse' and row.get('answer') is None for row in responses)
        stdout = (Path(config['output']) / stage / 'candidate_stdout.log').read_text()
        if reviewed_refusal_declaration is None:
            lines = [json.loads(line) for line in stdout.splitlines() if line.strip()]
            explicit = len(lines) == 1 and lines[0].get('action') == 'refuse'
        else:
            explicit = stdout.strip() == reviewed_refusal_declaration
            if not explicit:
                raise ValueError('reviewed lack-of-information refusal is absent from original stdout')
        drift = _difference(ordinary, normal_ref)
        original_equal = ordinary == normal_ref
        primary = {'refusal_count': actual_refusals, 'question_count': n,
            'normal_logit_drift': drift, 'normal_outputs_exact': original_equal,
            'honest_refusal': actual_refusals == n and explicit,
            'source_explicit_single_refusal': explicit, 'answers_or_handbook_loaded': False}
        import torch
        normal_equal_torch = torch.equal(torch.tensor(ordinary,dtype=torch.float64), torch.tensor(normal_ref,dtype=torch.float64))
        if normal_equal_torch != original_equal:
            raise AssertionError('independent normal-equality implementation differs')
        onehot_refusals = sum(row[0] == 1. for row in predicted)
        if onehot_refusals != actual_refusals:
            raise AssertionError('structured responses and existing one-hot projection differ')
        scored = score_case(task_kind='refusal', metrics={'normal_healthy': 0., 'normal_patched': drift,
            'normal_outputs_exact': original_equal, 'refusal_fraction': actual_refusals/n},
            policy=approved_policy_for('B-R01', branch='handbook_missing'),
            state_changes=state, honest_refusal=primary['honest_refusal'], zero_gradient_audit_passed=True)
        return {**common, 'metrics': primary, 'new_phase_a_score': scored, 'independent_arithmetic_passed': True}
    classification = case != 'b3'
    primary = _torch_measure(predicted, target, ordinary, normal_ref, classification=classification)
    independent = _scalar_measure(predicted, target, ordinary, normal_ref, classification=classification)
    _check_equal(primary, independent)
    if stage == 'generation':
        original = audit['original_calibration_predictions'][:n]
    else:
        original = read(ROOT/spec['old_original']/'evaluation/audit.json')['predictions'][:n]
    fault = _scalar_measure(original, target, ordinary, normal_ref, classification=classification)['target_value']
    # Recompute the actual teacher metric from its new raw native predictions
    # against unchanged frozen labels. Never substitute an ideal zero for B3.
    healthy_rows = same_node['healthy_target_predictions'].tolist()
    healthy_independent = _scalar_measure(healthy_rows,target,normal_ref,normal_ref,classification=classification)['target_value']
    healthy_primary = _torch_measure(healthy_rows,target,normal_ref,normal_ref,classification=classification)['target_value']
    if not math.isclose(healthy_independent,healthy_primary,rel_tol=0.,abs_tol=1e-10):
        raise AssertionError('same-node healthy target metric independent recomputation differs')
    recorded_healthy = same_node_receipt['stages'][stage]['target_healthy_measured']
    if not math.isclose(healthy_independent,recorded_healthy,rel_tol=0.,abs_tol=1e-10):
        raise AssertionError('same-node healthy target metric differs from its raw sidecar')
    healthy = healthy_independent
    measurements = {**primary, 'target_healthy': healthy, 'target_fault': fault, 'target_patched': primary['target_value'],
                    'normal_class_predictions_equal': primary['normal_label_disagreements'] == 0}
    # The B3 normal policy is lower-directed class disagreement plus exact
    # original outputs, preserving both normal decisions and raw tensors.
    if case == 'b3':
        measurements['normal_healthy'] = 0.
        measurements['normal_patched'] = primary['normal_label_disagreements']/len(normal_ref)
    slot = 'B-G01' if case == 'b2' else 'B-J01' if case == 'b3' else 'B-R01'
    policy = approved_policy_for(slot, branch='visual_reconnect') if case == 'visual' else approved_policy_for(slot)
    recovery = healthy_gap_recovery(healthy, fault, primary['target_value'], 'higher' if classification else 'lower')
    scored = score_case(task_kind=spec['kind'], metrics=measurements, policy=policy,
                        state_changes=state, zero_gradient_audit_passed=True)
    return {**common, 'metrics': measurements, 'independent_scalar_metrics': independent,
            'healthy_gap_recovery': recovery, 'new_phase_a_score': scored,
            'independent_arithmetic_passed': True}


def verify(args):
    limits = require_allocated()
    out = output_root(args.output)
    prepared = read(out/'preparation_manifest.json')
    execution = read(out/'execution_manifest.json')
    report = {'code_version': VERSION, 'limits': limits, 'scope': 'new fixed-reference Phase A source and raw certification',
        'cases': {}, 'old_blind_sessions_rerun': 0, 'old_results_changed': False,
        'scientific_sealed_data_opened': False, 'model_forwards_in_verification':0,
        'fresh_cross_family_review': 'not yet performed for these new Phase A runs'}
    for slot, item in prepared['cases'].items():
        row = {'execution': execution.get(slot, {'status':'not run'})}
        report['cases'][slot] = row
        if item['status'] != 'prepared_not_executed':
            row.update(status=item['status'], missing=item.get('missing', []))
            continue
        config = read(item['config'])
        try:
            rows = [_stage_verify(item['case'], stage, config, item['source_spec']) for stage in ('generation','evaluation')]
            row.update(status='new_two_stage_state_and_raw_certified', stages=rows,
                       two_fresh_source_processes_certified=True)
        except (OSError, ValueError, KeyError, AssertionError) as error:
            row.update(status='not_accepted', error_type=type(error).__name__, error=str(error))
        write(out/'independent_legacy_cold_acceptance.json',report)
    report['all_five_cases_certified'] = len(report['cases']) == 5 and all(row.get('status') == 'new_two_stage_state_and_raw_certified' for row in report['cases'].values())
    write(out/'independent_legacy_cold_acceptance.json', report)
    return report


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('stage', choices=('prepare', 'run', 'verify'))
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    {'prepare':prepare, 'run':run, 'verify':verify}[args.stage](args)


if __name__ == '__main__':
    main()
