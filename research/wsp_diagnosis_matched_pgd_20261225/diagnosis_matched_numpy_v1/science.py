"""Frozen public checkpoints, retained sufficient statistics, six final PGD edits."""
import json
import time
from pathlib import Path
import numpy as np
import matched_core as core
import checkpoint_reader
from io_utils import dump, save_array, sha, rational
from numpy_pgd import projected_gd

EXPECTED = {'features.1.weight': (32, 784), 'features.1.bias': (32,),
            'classifier.weight': (10, 32), 'classifier.bias': (10,)}


def validate_inputs(program, inputs, protocol, result_root):
    start = time.process_time()
    wall = time.perf_counter()
    audit = json.loads((program / 'PUBLIC_CHECKPOINT_STRUCTURAL_AUDIT.json').read_text())
    inspected = {x['id']: x for x in audit['cases']}
    prepared = []
    receipts = []
    for pin in protocol['cases']:
        case = pin['case']
        source = inputs / 'checkpoints' / (case + '.pt')
        assert sha(source.read_bytes()) == pin['checkpoint_SHA256']
        state = checkpoint_reader.read(source)
        assert set(state) == set(EXPECTED)
        for key, shape in EXPECTED.items():
            assert state[key].shape == shape and state[key].dtype == np.float32
            assert np.isfinite(state[key]).all()
        assert checkpoint_reader.identity(state) == pin['source_tensor_identity']
        original_audit = inspected[case]
        assert original_audit['tensor_identity_for_Torch_crosscheck'] == pin['source_tensor_identity']
        expected_tensors = {x['key']: x for x in original_audit['tensors']}
        for key in state:
            assert sha(state[key].tobytes()) == expected_tensors[key]['tensor_bytes_sha256']
        common = json.loads((inputs / case / 'COMMON_INPUT_RECEIPT.json').read_text())
        assert common['source_tensor_identity'] == pin['source_tensor_identity']
        assert common['checkpoint_SHA256'] == pin['checkpoint_SHA256']
        assert sha((program / 'author_train_small_models.py').read_bytes()) == common['author_class_source_SHA256']
        bank_path = inputs / case / 'COMMON_REPAIR_INPUTS.npz'
        assert sha(bank_path.read_bytes()) == common['common_bank_sha256']
        with np.load(bank_path, allow_pickle=False) as bank:
            H = bank['H'].copy()
            T = bank['T'].copy()
            W = bank['source_weight'].copy()
            bias = bank['source_bias'].copy()
        assert H.shape == (200, 32) and H.dtype == np.float32
        assert T.shape == (200, 10) and T.dtype == np.float64
        assert sha(H.tobytes()) == pin['H_F32_SHA256']
        assert sha(T.tobytes()) == pin['T_F64_SHA256']
        assert W.tobytes() == state['classifier.weight'].tobytes()
        assert bias.tobytes() == state['classifier.bias'].tobytes()
        stats = core.exact_statistics(H, T)
        radius = core.shared_radius(W, stats, pin['diagnosed_row'])
        assert radius['radius'] == pin['radius']['radius']
        for key in ['physical_cap2_exact', 'rounding_guard2_exact']:
            assert radius[key] == rational(pin['radius'][key])
        target = result_root / case
        target.mkdir()
        dump(target / 'EXACT_STATISTICS.json', {k: stats[k] for k in
             ['G_exact', 'N_exact', 'C_exact', 'g2', 'n2_rows', 'H_sha256', 'T_sha256']})
        receipt = {'case': case, 'checkpoint_SHA256': pin['checkpoint_SHA256'],
                   'source_tensor_identity': checkpoint_reader.identity(state),
                   'all_four_source_tensors_byte_verified': True,
                   'common_input_SHA256': sha(bank_path.read_bytes()),
                   'H_F32_SHA256': sha(H.tobytes()), 'T_F64_SHA256': sha(T.tobytes()),
                   'author_graph_source_SHA256': common['author_class_source_SHA256'],
                   'original_feature_source_bridge': common['full_model_feature_noop_bitwise'],
                   'new_model_calls': 0, 'new_feature_calls': 0,
                   'radius': radius, 'statistics_CPU_seconds': stats['statistics_CPU_seconds']}
        dump(target / 'INPUT_BRIDGE.json', receipt)
        receipts.append(receipt)
        prepared.append((pin, state, W, stats, radius))
    return prepared, {'passed': True, 'cases': receipts, 'all_cases_verified_before_first_real_update': True,
                      'CPU_seconds': time.process_time() - start,
                      'wall_seconds': time.perf_counter() - wall}


def full_state_identity_gate(source, edited, retained):
    candidate = {k: np.ascontiguousarray(v).copy() for k, v in source.items()}
    candidate['classifier.weight'] = np.ascontiguousarray(edited).copy()
    reference = {k: np.ascontiguousarray(v).copy() for k, v in source.items()}
    reference['classifier.weight'] = np.ascontiguousarray(retained).copy()
    checks = {}
    for key in sorted(EXPECTED):
        a, b = candidate[key], reference[key]
        checks[key] = {'shape': list(a.shape), 'dtype': str(a.dtype),
                       'candidate_SHA256': sha(a.tobytes()),
                       'reference_SHA256': sha(b.tobytes()),
                       'equal': bool(a.shape == b.shape and a.dtype == b.dtype and a.tobytes() == b.tobytes())}
        if key != 'classifier.weight':
            assert a.tobytes() == source[key].tobytes()
    all_equal = all(x['equal'] for x in checks.values())
    source_equal = all(candidate[k].tobytes() == source[k].tobytes() for k in EXPECTED)
    return candidate, {'all_four_tensor_bytes_equal_to_same_domain_direct': all_equal,
                       'all_four_tensor_bytes_equal_to_source': source_equal,
                       'candidate_tensor_identity': checkpoint_reader.identity(candidate),
                       'reference_tensor_identity': checkpoint_reader.identity(reference),
                       'source_tensor_identity': checkpoint_reader.identity(source),
                       'tensor_checks': checks,
                       'unchanged_bias_and_feature_tensor_bytes': True,
                       'artifact_container_bytes_not_claimed_identical': True,
                       'allowed_reference_menu': ['same_domain_retained_direct', 'source'],
                       'new_forward_calls': 0}


def fit_case(inputs, result_root, prepared, activity, persist):
    pin, source, W, stats, info = prepared
    case = pin['case']
    folder = result_root / case
    R = info['radius']
    start = time.process_time()
    wall = time.perf_counter()
    source_identity = checkpoint_reader.identity(source)
    result = {'case': case, 'radius': info, 'candidates': {}, 'pairs': {},
              'retained_direct': {}, 'new_direct_solves': 0, 'new_Adam_updates': 0,
              'new_Torch_updates': 0, 'new_numpy_PGD_updates': 0, 'new_model_calls': 0,
              'completed': False}
    for domain, rows in [('full', tuple(range(10))), ('row', (pin['diagnosed_row'],))]:
        old_name = domain + '_direct'
        name = domain + '_NumPy_PGD'
        old = inputs / case
        c = time.process_time()
        w = time.perf_counter()
        metadata_path = old / (old_name + '.json')
        artifact_path = old / (old_name + '.npz')
        assert sha(metadata_path.read_bytes()) == pin['direct_candidates'][old_name]['metadata_SHA256']
        assert sha(artifact_path.read_bytes()) == pin['direct_candidates'][old_name]['artifact_SHA256']
        metadata = json.loads(metadata_path.read_text())
        with np.load(artifact_path, allow_pickle=False) as bank:
            direct = bank['continuous_delta'].copy()
            old_weight = bank['classifier_weight'].copy()
        check_weight, check_serial = core.serialize_candidate(W, direct, rows, info)
        assert check_weight.tobytes() == old_weight.tobytes()
        lower = core.exact_dual_lower_bound(stats, direct, rows, metadata['fit']['mu'], R) if R else stats['C_exact']
        assert lower == rational(metadata['continuous_LB_exact'])
        physical = core.exact_dual_lower_bound_radius2(stats, direct, rows, metadata['fit']['mu'], info['physical_cap2_exact']) if R else None
        if physical is not None:
            assert physical == rational(metadata['physical_cap_LB_exact'])
        result['retained_direct'][old_name] = {
            'original_fit_metadata': metadata['fit'],
            'original_candidate_JSON_SHA256': sha(metadata_path.read_bytes()),
            'original_candidate_NPZ_SHA256': sha(artifact_path.read_bytes()),
            'original_choice': pin['direct_candidates'][old_name]['choice'],
            'new_verification_CPU_seconds': time.process_time() - c,
            'new_verification_wall_seconds': time.perf_counter() - w,
            'refit': False}
        before = activity['completed_real_updates']
        activity['phase'] = 'fit:' + case + ':' + name
        persist()

        def progress(event):
            activity['inflight'] = {'case': case, 'arm': name, **event}
            activity['completed_real_updates'] = before + event['actual_updates_completed']
            persist()

        D, fit = projected_gd(stats, rows, R, progress=progress, steps=1024)
        activity['completed_real_updates'] = before + fit['actual_updates']
        activity['inflight'] = None
        persist()
        result['new_numpy_PGD_updates'] += fit['actual_updates']
        c = time.process_time()
        w = time.perf_counter()
        value = core.objective_exact(stats, D, rows)
        assert value >= lower
        edited, serial = core.serialize_candidate(W, D, rows, info)
        stored = core.objective_rational(stats, core.effective_delta_exact(W, edited, rows), rows)
        assert physical is None or stored >= physical
        pair = core.matching_pair(R, check_serial, serial)
        full_state, gate = full_state_identity_gate(source, edited, old_weight)
        assert checkpoint_reader.identity(source) == source_identity
        verify = {'CPU_seconds': time.process_time() - c,
                  'wall_seconds': time.perf_counter() - w}
        c = time.process_time()
        w = time.perf_counter()
        path = folder / (name + '.npz')
        artifact_sha = save_array(path, continuous_delta=D, classifier_weight=edited)
        with np.load(path, allow_pickle=False) as bank:
            assert bank['continuous_delta'].tobytes() == D.tobytes()
            assert bank['classifier_weight'].tobytes() == edited.tobytes()
        full_path = folder / (name + '_full_state.npz')
        full_sha = save_array(full_path, **full_state)
        with np.load(full_path, allow_pickle=False) as bank:
            assert set(bank.files) == set(EXPECTED)
            assert all(bank[k].tobytes() == full_state[k].tobytes() for k in EXPECTED)
        item = {'rows': list(rows), 'method': 'NumPy_explicit_gradient_PGD', 'fit': fit,
                'continuous_J_exact': value, 'continuous_LB_exact': lower,
                'continuous_gap_exact': value - lower,
                'retained_direct_continuous_J_exact': rational(metadata['continuous_J_exact']),
                'stored_F32_J_exact': stored, 'physical_cap_LB_exact': physical,
                'stored_physical_cap_gap_exact': None if physical is None else stored - physical,
                'serialization': serial, 'paired_norm_qualification': pair,
                'full_model_tensor_byte_gate': gate,
                'artifact': path.name, 'artifact_SHA256': artifact_sha,
                'full_state_artifact': full_path.name, 'full_state_artifact_SHA256': full_sha,
                'exact_verification': verify,
                'artifact_save_CPU_seconds': time.process_time() - c,
                'artifact_save_wall_seconds': time.perf_counter() - w}
        dump(folder / (name + '.json'), item)
        result['candidates'][name] = item
        result['pairs'][domain] = pair
        dump(folder / 'FIT_PROGRESS.json', result)
    result.update(completed=True, CPU_seconds=time.process_time() - start,
                  wall_seconds=time.perf_counter() - wall)
    dump(folder / 'FIT_RESULT.json', result)
    return result
