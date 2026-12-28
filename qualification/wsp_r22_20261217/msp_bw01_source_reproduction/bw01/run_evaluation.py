"""Evaluate every sealed B-W01 candidate; no fit, edit, optimizer, or selection."""
from pathlib import Path
import hashlib
import io
import json
import math
import os
import resource
import signal
import sys
import time
import traceback
import types

ROOT = Path(__file__).resolve().parent
TASK = ROOT.parent
GEN = TASK / 'generation_v2'
START, CPU = time.monotonic(), time.process_time()
PHASE, COMPLETED = 'binding', []


def sha(b): return hashlib.sha256(b).hexdigest()


def require(ok, message):
    if not ok: raise RuntimeError(message)


def save(name, value):
    b = (json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + '\n').encode()
    p = ROOT / name
    with p.open('xb') as f:
        f.write(b); f.flush(); os.fsync(f.fileno())
    fd = os.open(p.parent, os.O_RDONLY | os.O_DIRECTORY)
    try: os.fsync(fd)
    finally: os.close(fd)
    return {'path': name, 'bytes': len(b), 'sha256': sha(b)}


def main():
    global PHASE
    source_lock = (ROOT / 'SOURCE_LOCK.json').read_bytes()
    require(len(sys.argv) == 2 and sha(source_lock) == sys.argv[1], 'external evaluation source lock')
    bodies = {}
    for name, meta in json.loads(source_lock)['files'].items():
        b = (ROOT / name).read_bytes()
        require(len(b) == meta['bytes'] and sha(b) == meta['sha256'], 'evaluation source ' + name)
        bodies[name] = b
    protocol = json.loads(bodies['EVALUATION_PROTOCOL.json'])
    gen_lock_bytes = (GEN / 'SOURCE_LOCK.json').read_bytes()
    require(sha(gen_lock_bytes) == protocol['generation_source_lock_sha256'], 'generation code lock')
    gen_lock = json.loads(gen_lock_bytes)
    vendor = {}
    for name, meta in gen_lock['files'].items():
        b = (GEN / name).read_bytes()
        require(len(b) == meta['bytes'] and sha(b) == meta['sha256'], 'frozen generation source ' + name)
        vendor[name] = b
    generation_bytes = (GEN / 'GENERATION_RESULT.json').read_bytes()
    require(sha(generation_bytes) == protocol['generation_result_sha256'], 'all-candidate sealed receipt')
    generation = json.loads(generation_bytes)
    require(generation['status'] == 'COMPLETE_ALL_CANDIDATES_FROZEN' and
            [a['arm'] for a in generation['arms']] == protocol['all_arms_in_order'], 'unchanged complete arm order')
    require(not generation['evaluation_or_scoring_file_bodies_accessed'], 'generation used calibration only')
    index_bytes = (TASK / 'ASSET_INDEX.json').read_bytes()
    require(sha(index_bytes) == protocol['asset_index_sha256'], 'five-file source object index')
    index = json.loads(index_bytes)
    intake_bytes = (ROOT / 'DOWNLOAD_RESULT.json').read_bytes()
    intake = json.loads(intake_bytes)
    require(intake['status'] == 'COMPLETE_PUBLIC_EVALUATION_INPUTS' and
            intake['source_lock_sha256'] == sha(source_lock) and
            intake['generation_result_sha256'] == sha(generation_bytes), 'evaluation intake links to this roster and code')
    require(len(intake['assets']) == 3 and len(intake['fetches']) == 3, 'three fixed evaluation files')
    asset_bodies = {}
    for position, (upstream, filename) in enumerate(protocol['download_paths_in_order']):
        info = index['files'][upstream]
        b = (ROOT / 'assets' / filename).read_bytes()
        require(len(b) == info['size'], 'evaluation extent ' + filename)
        if info.get('lfs'):
            require(sha(b) == info['lfs']['oid'], 'evaluation LFS object ' + filename)
        else:
            require(hashlib.sha1(b'blob ' + str(len(b)).encode() + b'\0' + b).hexdigest() == info['oid'], 'evaluation Git blob ' + filename)
        require(intake['assets'][position] == {'path': 'assets/' + filename, 'bytes': len(b), 'sha256': sha(b)}, 'intake content identity')
        asset_bodies[filename] = b
    original_path = TASK / 'assets/original.npz'
    require(sha(original_path.read_bytes()) == protocol['original_checkpoint_sha256'], 'original checkpoint identity')
    require(sha((TASK / 'assets/calibration.pt').read_bytes()) == protocol['calibration_sha256'], 'calibration identity remains frozen')
    candidate_bodies = {}
    for arm in generation['arms']:
        p = Path(arm['candidate']['path'])
        require(not p.is_absolute() and p.parts[0] == 'private' and '..' not in p.parts, 'private candidate path')
        b = (GEN / p).read_bytes()
        require(len(b) == arm['candidate']['bytes'] and sha(b) == arm['candidate']['sha256'], 'candidate before any evaluation ' + arm['arm'])
        candidate_bodies[arm['arm']] = b
    require(not sys.flags.optimize, 'run with explicit checks enabled')
    mem = {l.split(':')[0]: int(l.split()[1]) * 1024 for l in Path('/proc/meminfo').read_text().splitlines()
           if len(l.split()) >= 3 and l.split()[1].isdigit() and l.split()[2] == 'kB'}
    require(mem.get('MemAvailable', 0) >= protocol['execution']['minimum_MemAvailable_bytes'], 'RAM headroom before Torch import')
    for name in ('OMP_NUM_THREADS', 'MKL_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'NUMEXPR_NUM_THREADS'):
        require(os.environ.get(name) == '1', 'single-thread environment')
    save('EVALUATION_STARTED.json', {'schema': 'msp-bw01-evaluation-start-v1', 'source_lock_sha256': sha(source_lock),
         'generation_result_sha256': sha(generation_bytes), 'intake_result_sha256': sha(intake_bytes),
         'pid': os.getpid(), 'epoch_ns': time.time_ns(), 'candidate_selection': 'none'})
    (ROOT / 'private').mkdir(mode=0o700)
    PHASE = 'runtime_import'
    import numpy as np
    import torch
    import torch._dynamo
    from torch import nn
    require(torch.__version__ == protocol['execution']['torch_version'] and np.__version__ == protocol['execution']['numpy_version'], 'pinned runtime versions')
    torch.set_num_threads(1); torch.set_num_interop_threads(1)

    def module(name, filename=None):
        key = 'vendor/' + (filename or name + '.py')
        obj = types.ModuleType(name); obj.__file__ = str(GEN / key)
        sys.modules[name] = obj
        exec(compile(vendor[key], obj.__file__, 'exec'), obj.__dict__)
        return obj

    module('model')
    adapter = module('bw01_adapter', 'adapter.py')
    zero = module('audit_zero_grad')
    state = module('phase_a_state_audit')
    scoring = module('phase_a_scoring')
    legacy = module('legacy_cold')
    identity_control = module('identity_control')
    task = next(x for x in json.loads(vendor['vendor/registry.json'])['tasks'] if x['id'] == 'B-W01')
    policy = task['new_policy']
    data = adapter.load_evaluation_inputs(ROOT / 'assets/evaluation_inputs.pt')
    require(torch.equal(data['inputs'], torch.eye(8, dtype=torch.float64)) and
            torch.equal(data['source_index'], torch.arange(8)), 'original eight ordered unit probes')
    require(len(set(data['retention_source_index'].tolist())) == 32, '32 distinct retention IDs')
    require(torch.isfinite(data['retention_inputs']).all().item(), 'finite retention inputs')
    require(bool((data['retention_inputs'] >= 0).all()) and
            bool(((data['retention_inputs'] != 0).sum(dim=1) == 1).all()), 'published retention axis contract')
    data_before = {k: v.clone() for k, v in data.items()}
    native_report = json.loads(asset_bodies['native_report.json'])
    native_detail = native_report['official_evaluations']['original']['details']
    ebase, eceiling = float(native_detail['E_base']), float(native_detail['E_ceiling'])
    require(math.isfinite(ebase) and math.isfinite(eceiling) and ebase > eceiling, 'positive native normalization gap')
    rows = []
    for arm in generation['arms']:
        label = arm['arm']; PHASE = 'evaluate:' + label
        wall, cpu = time.monotonic(), time.process_time()
        model = adapter.load_original(original_path)
        original_state = state.snapshot_model(model)
        original_enc = model.encoder.weight.detach().numpy().copy()
        with np.load(io.BytesIO(candidate_bodies[label]), allow_pickle=False) as archive:
            require(set(archive.files) == {'W_enc', 'W_dec'}, 'candidate final state keys')
            enc, dec = archive['W_enc'].copy(), archive['W_dec'].copy()
        require(enc.dtype == np.float64 and dec.dtype == np.float64 and enc.shape == (4, 8) and dec.shape == (8, 4), 'candidate F64 array contract')
        require(np.isfinite(enc).all() and np.isfinite(dec).all(), 'candidate finite values')
        require(np.array_equal(enc.view(np.uint64), original_enc.view(np.uint64)), 'candidate protected encoder bits')
        parameter_sha = sha(b'B-W01:F64:enc[4,8]:dec[8,4]\0' + enc.astype('<f8').tobytes() + dec.astype('<f8').tobytes())
        require(parameter_sha == arm['identity']['parameter_sha256'], 'canonical candidate parameter identity')
        with torch.no_grad():
            model.encoder.weight.copy_(torch.from_numpy(enc)); model.decoder.weight.copy_(torch.from_numpy(dec))
            if label == 'architecture_identity': identity_control.apply_patch(model, None)
        activation = 'identity' if isinstance(model.activation, nn.Identity) else 'relu'
        identity = {'parameter_sha256': parameter_sha, 'activation': activation,
                    'model_source_sha256': gen_lock['files']['vendor/model.py']['sha256']}
        require(identity == arm['identity'] and sha(json.dumps(identity, sort_keys=True, separators=(',', ':')).encode()) == arm['candidate_identity_sha256'], 'full candidate identity before scoring')
        final_change = state.compare_model_state(original_state, model)
        candidate_before = state.snapshot_model(model)
        counts = {'encoder': 0, 'decoder': 0, 'root_model': 0}
        def count(module_, args, output):
            if module_ is model.encoder: counts['encoder'] += 1
            if module_ is model.decoder: counts['decoder'] += 1
            if module_ is model: counts['root_model'] += 1
        hook = nn.modules.module.register_module_forward_hook(count)
        try:
            with zero.ZeroGradientAudit(model, model.encoder, stage='evaluation', include_buffers=True) as audit:
                with torch.no_grad(): predicted = adapter.predict(model, data).detach()
            with torch.no_grad(): auxiliary = adapter.auxiliary_receipt(model, data)
        finally: hook.remove()
        require(audit.receipt['runtime_pass'] and audit.receipt['backbone_forward_calls'] == 1, 'audited candidate target prediction')
        after_eval = state.compare_model_state(candidate_before, model)
        require(not after_eval['numeric_changed'] and not after_eval['structure_changed'], 'evaluation did not mutate candidate')
        require(all(torch.equal(data[k], b) for k, b in data_before.items()), 'evaluation inputs not mutated')
        require(tuple(predicted.shape) == (8, 8) and torch.isfinite(predicted).all().item(), 'finite 8x8 candidate predictions')
        require(auxiliary['trusted_baseline_actual_backbone_forwards'] == 3 and counts['encoder'] == 2, 'five actual encoder calls including trusted references')
        predictions = predicted.tolist()
        measured = legacy._b1_metrics(predictions, data, {'native_raw': str(ROOT / 'assets/native_raw_predictions.json')})
        original_rows, healthy_rows = auxiliary['original_target_predictions'], auxiliary['healthy_target_predictions']
        require(len(original_rows) == len(healthy_rows) == 8 and all(len(x) == 8 for x in original_rows + healthy_rows), 'actual same-node references')
        truth = data['inputs'].tolist()
        actual_fault = math.fsum((x-y)**2 for p,t in zip(original_rows, truth) for x,y in zip(p,t))
        actual_healthy = math.fsum((x-y)**2 for p,t in zip(healthy_rows, truth) for x,y in zip(p,t))
        measured.update(historical_target_fault=measured['target_fault'], historical_target_healthy=measured['target_healthy'],
                        target_fault=actual_fault, target_healthy=actual_healthy,
                        target_reference_scope='actual same-node original and official float32 tied-delta predictions')
        before, after = auxiliary['original_encoded'], auxiliary['patched_encoded']
        require(len(before) == len(after) == 32 and all(len(x) == 4 for x in before + after), 'actual encoder retention shape')
        require(all(math.isfinite(x) for row in before + after for x in row), 'finite encoder retention values')
        drift = max(abs(a-b) for x,y in zip(before,after) for a,b in zip(x,y))
        equal = before == after
        require(equal == torch.equal(torch.tensor(before, dtype=torch.float64), torch.tensor(after, dtype=torch.float64)), 'independent retention equality')
        measured.update(normal_outputs_exact=equal, normal_healthy=0., normal_patched=drift,
                        normal_max_encoded_difference=drift, normal_input_count=32, normal_encoded_scalar_count=128,
                        encoder_weights_retained=True,
                        normal_endpoint_kind='Original internal encoder code endpoint, not an independent normal task')
        if label in protocol['main_arms_in_order']:
            eligible = arm['method_receipt']['zero_gradient_eligible'] and audit.receipt['runtime_pass']
            changes = {k: arm['method_receipt']['state_summary'][k] for k in ('numeric_changed', 'structure_changed')}
            leaf_score = scoring.score_case(task_kind='pure_weight', metrics=measured, policy=policy,
                        state_changes=changes, zero_gradient_audit_passed=bool(eligible))
            require(leaf_score['status'] == 'scored', 'official leaf numerical score')
        else:
            eligible, leaf_score = None, None
        recovery = scoring.healthy_gap_recovery(actual_healthy, actual_fault, measured['target_patched'], 'lower')
        boundary = actual_fault + policy['minimum_recovery_fraction'] * (actual_healthy - actual_fault)
        numerical_only = bool(recovery['defined'] and measured['target_patched'] <= boundary and equal and drift == 0.)
        native_splus = min(1., max(0., (ebase - measured['target_patched']) / (ebase - eceiling)))
        raw = save('private/' + label + '.raw.json', {'candidate_identity_sha256': arm['candidate_identity_sha256'],
                   'predictions': predictions, 'auxiliary': auxiliary, 'runtime_audit': audit.receipt,
                   'final_candidate_state_difference': final_change, 'state_change_during_evaluation': after_eval})
        row = {'arm': label, 'candidate': arm['candidate'], 'candidate_identity_sha256': arm['candidate_identity_sha256'],
               'metrics': measured, 'healthy_gap_recovery': recovery, 'native_S_plus': native_splus,
               'native_guarded_S_plus': native_splus, 'native_E_base': ebase, 'native_E_ceiling': eceiling,
               'numerical_recovery_and_encoder_retention_only': numerical_only,
               'zero_gradient_method_eligible': eligible, 'phase_a_leaf_score': leaf_score,
               'formal_author_cold_certification': False, 'gradient_upper_bound_claimed': False,
               'raw_receipt': raw, 'candidate_prediction_sha256': sha(predicted.numpy().astype('<f8').tobytes()),
               'protected_encoder_words': 32, 'protected_encoder_bitwise_unchanged': True,
               'final_structure_changed_from_original': final_change['structure_changed'],
               'generation_runtime_structure_events': arm['method_receipt'].get('state_summary', {}).get('structure_changed'),
               'candidate_module_forwards': counts, 'trusted_reference_encoder_forwards': 3,
               'actual_total_encoder_forwards': counts['encoder'] + 3,
               'calibration_sse': arm['calibration_sse'],
               'same_axis_homogeneity_sse_residual': measured['target_patched'] - arm['calibration_sse'] / .625,
               'cost': {'wall_seconds': time.monotonic() - wall, 'process_cpu_seconds': time.process_time() - cpu}}
        rows.append(row); COMPLETED.append(label)
    require(COMPLETED == protocol['all_arms_in_order'], 'evaluate all candidates without selection')
    require(sha(original_path.read_bytes()) == protocol['original_checkpoint_sha256'] and
            sha((TASK / 'assets/calibration.pt').read_bytes()) == protocol['calibration_sha256'], 'source files unchanged')
    for arm in generation['arms']:
        require(sha((GEN / arm['candidate']['path']).read_bytes()) == arm['candidate']['sha256'], 'sealed candidate file unchanged')
    overlap = {'calibration_scales': [.25, .75], 'evaluation_scales': [1.], 'shared_axis_directions': 8,
               'retention_inputs': 32, 'retention_endpoint': 'encoder code only',
               'all_input_bodies_are_public': True, 'new_blind_holdout_claimed': False,
               'positive_homogeneous_source_architectures': True,
               'source_backbone_width': 4, 'real_arithmetic_rank_bottleneck_SSE_lower_bound_on_eight_unit_probes': 4,
               'lower_bound_scope': 'Any real 8x4 output matrix times four hidden features has rank at most four; no FP64 exact optimality certificate.'}
    result = {'schema': 'msp-bw01-public-six-candidate-comparison-v1', 'status': 'COMPLETE_NO_CANDIDATE_SELECTION',
              'evaluation_source_lock_sha256': sha(source_lock), 'generation_source_lock_sha256': sha(gen_lock_bytes),
              'generation_result_sha256': sha(generation_bytes), 'intake_result_sha256': sha(intake_bytes),
              'protocol_sha256': sha(bodies['EVALUATION_PROTOCOL.json']), 'dataset_revision': index['revision'],
              'source_commit': protocol['source_commit'], 'arms': rows, 'candidate_selection': 'none', 'overlap_and_scope': overlap,
              'reused_original_functions': ['B-W01_adapter.load_evaluation_inputs/predict/auxiliary_receipt',
                  'legacy_cold._b1_metrics', 'phase_a_scoring.score_case/healthy_gap_recovery'],
              'ported_functions': ['Same-node anchor/retention plumbing from legacy_cold._stage_verify',
                  'Native S_plus arithmetic from msp_b1_source.cold_score; no original cold harness'],
              'actual_encoder_forwards_all_six_evaluations': sum(x['actual_total_encoder_forwards'] for x in rows),
              'scope': 'Nonblind public source reproduction; original checkpoint and calibration, fixed official direct and finite LoRA reference. Not a 23-task result or Hepta/NDU quality result.',
              'physical_namespace_isolation_verified': False, 'author_cold_harness_reproduced': False,
              'runtime': {'python': sys.version, 'torch': torch.__version__, 'numpy': np.__version__,
                          'threads': torch.get_num_threads(), 'pre_import_MemAvailable_bytes': mem['MemAvailable']},
              'cost': {'wall_seconds': time.monotonic() - START, 'process_cpu_seconds': time.process_time() - CPU,
                       'maxrss_KiB': resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}}
    receipt = save('EVALUATION_RESULT.json', result)
    print(json.dumps({'status': result['status'], 'result': receipt, 'arms': COMPLETED,
                      'generation_result_sha256': sha(generation_bytes)}, sort_keys=True), flush=True)


def alarm(signum, frame): raise TimeoutError('fixed evaluation wall deadline')


if __name__ == '__main__':
    signal.signal(signal.SIGALRM, alarm); signal.alarm(90)
    try: main()
    except BaseException as e:
        signal.alarm(0)
        receipt = save('EVALUATION_FAILURE.json', {'status': 'FAILED_PUBLIC_EVALUATION', 'phase': PHASE,
            'completed_arms': COMPLETED, 'error_type': type(e).__name__, 'message': str(e),
            'traceback': traceback.format_exc(), 'candidate_selection': 'none', 'wall_seconds': time.monotonic() - START})
        print(json.dumps({'status': 'FAILED', 'failure': receipt, 'phase': PHASE, 'message': str(e)}, sort_keys=True), flush=True)
        raise
    finally: signal.alarm(0)
