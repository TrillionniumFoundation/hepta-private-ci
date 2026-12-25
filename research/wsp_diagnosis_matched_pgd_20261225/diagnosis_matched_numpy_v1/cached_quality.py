"""Reuse retained F32 predictions only after exact full-tensor identity gates.

These are audits of previously measured predictions, never new model forwards.
All final candidates and all validation choices are sealed before test reuse.
"""
import time
import numpy as np
from fractions import Fraction
from io_utils import dump, sha, utc
from validation_contract import select, paired_changes


def matrix(labels, predictions):
    value = np.zeros((10, 10), dtype=np.int64)
    np.add.at(value, (labels, predictions), 1)
    return value.tolist()


def metric(labels, predictions, source):
    confusion = matrix(labels, predictions)
    recalls = [Fraction(row[i], sum(row)) for i, row in enumerate(confusion)]
    return {'confusion': confusion, 'balanced_accuracy_exact': sum(recalls) / 10,
            'correct': int(np.sum(labels == predictions)), 'examples': int(len(labels)),
            **paired_changes(source, predictions, labels)}


def read_predictions(prior_results, pin, split):
    source = prior_results / pin['case'] / (split + '_predictions.npz')
    bridge = pin['prediction_bridge'][split]
    assert sha(source.read_bytes()) == bridge['original_npz_sha256']
    arrays = {}
    with np.load(source, allow_pickle=False) as bank:
        assert list(bank.files) == bridge['keys']
        for key, specification in bridge['arrays'].items():
            value = bank[key].copy()
            assert list(value.shape) == specification['shape']
            assert str(value.dtype) == specification['dtype']
            assert sha(value.tobytes()) == specification['sha256']
            arrays[key] = value
    return arrays, {'original_file_SHA256': bridge['original_npz_sha256'],
                    'verified_array_names': list(arrays), 'new_model_forward_calls': 0,
                    'original_F32_execution': 'Colab CPU Torch 2.14.1+cpu, one Torch thread, original MLP32 eval graph',
                    'scope': 'Retained prediction reuse for full-tensor-byte-identical state; no claim about new-runtime F32 kernels'}


def run(protocol, prior_results, fit_results, result_root, candidate_seal_sha):
    start = time.process_time()
    wall = time.perf_counter()
    choices = {}
    evaluation = {}
    gate_map = {}
    for pin, fit in zip(protocol['cases'], fit_results):
        case = pin['case']
        assert case == fit['case']
        choices[case] = {}
        evaluation[case] = {}
        gate_map[case] = {}
        for domain in ['full', 'row']:
            name = domain + '_NumPy_PGD'
            item = fit['candidates'][name]
            gate = item['full_model_tensor_byte_gate']
            reference = None
            if gate['all_four_tensor_bytes_equal_to_same_domain_direct']:
                reference = domain + '_direct'
            elif gate['all_four_tensor_bytes_equal_to_source']:
                reference = 'source'
            gate_map[case][name] = reference
        for split in ['repair', 'validation']:
            if not any(x is not None for x in gate_map[case].values()):
                evaluation[case][split] = {'quality': 'unknown', 'new_model_calls': 0}
                continue
            arrays, receipt = read_predictions(prior_results, pin, split)
            labels = arrays['labels']
            source = arrays['source']
            values = {'source': metric(labels, source, source)}
            for domain in ['full', 'row']:
                name = domain + '_NumPy_PGD'
                reference = gate_map[case][name]
                if reference is None:
                    values[name] = {'quality': 'unknown', 'reason': 'FULL_TENSOR_BYTES_DIFFER'}
                    continue
                values[name] = {**metric(labels, arrays[reference], source),
                                'reused_prediction_key': reference,
                                'full_tensor_byte_identity_verified': True,
                                'new_model_calls': 0}
                if split == 'validation':
                    eligible = fit['pairs'][domain]['qualified']
                    choice = select(values['source']['confusion'], values[name]['confusion'], eligible)
                    choice.update(selected_state=name if choice['accepted'] else 'source',
                                  reused_prediction_key=reference, new_model_calls=0,
                                  prediction_measurement='previous v2 F32 model execution')
                    choices[case][name] = choice
            evaluation[case][split] = {'receipt': receipt, 'metrics': values}
        for domain in ['full', 'row']:
            name = domain + '_NumPy_PGD'
            if name not in choices[case]:
                choices[case][name] = {'selected': 'unknown', 'accepted': None,
                                      'reason': 'FULL_TENSOR_BYTES_DIFFER; no new inference available',
                                      'logical_menu': ['source', 'final'],
                                      'logical_validation_budget': 2,
                                      'test_used': False, 'new_model_calls': 0}
    seal = {'sealed_at_utc': utc(), 'candidate_seal_SHA256': candidate_seal_sha,
            'choices': choices, 'new_candidate_count': 6,
            'planned_new_logical_validation_slots': 12,
            'old_direct_logical_validation_slots': 12,
            'old_direct_choices_changed': False,
            'test_predictions_reopened_before_seal': False,
            'new_model_calls': 0, 'previous_test_exposure_disclosed': True}
    seal_sha = dump(result_root / 'VALIDATION_CHOICE_SEAL.json', seal)
    for pin in protocol['cases']:
        case = pin['case']
        if not any(x is not None for x in gate_map[case].values()):
            evaluation[case]['exposed_test_repeat'] = {'quality': 'unknown', 'new_model_calls': 0}
            continue
        arrays, receipt = read_predictions(prior_results, pin, 'exposed_test_repeat')
        labels = arrays['labels']
        source = arrays['source']
        values = {'source': metric(labels, source, source)}
        for domain in ['full', 'row']:
            name = domain + '_NumPy_PGD'
            reference = gate_map[case][name]
            if reference is None:
                values[name] = {'quality': 'unknown', 'reason': 'FULL_TENSOR_BYTES_DIFFER'}
                continue
            choice = choices[case][name]
            selected_key = reference if choice['accepted'] else 'source'
            values[name] = {'final_candidate': metric(labels, arrays[reference], source),
                            'validation_selected': metric(labels, arrays[selected_key], source),
                            'reused_final_prediction_key': reference,
                            'reused_selected_prediction_key': selected_key,
                            'new_model_calls': 0,
                            'already_exposed_test_repeat': True}
        evaluation[case]['exposed_test_repeat'] = {'receipt': receipt, 'metrics': values}
    result = {'schema': 'hepta.wsp.numpy_pgd.cached_quality.v1',
              'full_tensor_byte_gates': gate_map, 'choices': choices,
              'evaluation': evaluation, 'validation_seal_SHA256': seal_sha,
              'new_model_calls': 0, 'new_feature_calls': 0,
              'test_is_new_holdout': False,
              'matching_reference_was_not_optimization_target': True,
              'CPU_seconds': time.process_time() - start,
              'wall_seconds': time.perf_counter() - wall}
    dump(result_root / 'CACHED_QUALITY.json', result)
    return result
