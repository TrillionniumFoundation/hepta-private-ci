"""Whole-result independent saved consumer. Does not import any producer module."""
import hashlib
from fractions import Fraction as F
import jvr_words as W
import jvr_model as M
import jvr_forward as V
import jvr_reverse_fd as R
import jvr_jvp as D
import jvr_local as L
import jvr_negative as N


def inspect(files, reference, local_input, emit_check, guard):
    required = {'REFERENCE_RESULT.json', 'CALL_OBSERVER.json', 'JVP_ROOT_WITNESSES.jsonl',
                'JVP_00.json', 'JVP_01.json', 'JVP_02.json', 'JVP_03.json',
                'LOCAL_INTERFACES.json', 'NEGATIVE_MUTATIONS.json', 'RESULT.json'}
    W.require(type(files) is dict and set(files) == required and all(type(v) is bytes for v in files.values()),
              'Exact complete ten-file mathematical result set')
    audit = W.Audit(emit_check, guard)
    model = M.admit(reference, audit)
    result = W.parse(files['REFERENCE_RESULT.json'])
    values, risks = V.inspect(model, model['theta'], result['forward'], audit, 'central', central=True)
    gradient = R.reverse(model, result, risks, audit)
    forward_observer, fd_overlaps = R.fd(model, reference, result, gradient, audit)
    expected = {'schema': 'ndu.joint-gradient.reference-result.v1',
        'input_canonical_sha256': hashlib.sha256(W.canonical(reference['model'])).hexdigest(),
        'theta': reference['theta'], 'root': model['root'], 'value': W.pack(values[model['root']]),
        'gradient': [W.pack(x) for x in gradient], 'forward': result['forward'], 'reverse': result['reverse'],
        'finite_differences': result['finite_differences'], 'nodes': 10, 'edges': 11,
        'gradient_semantics': 'exact-real-affine-data-interval', 'actual_model_gradient_qualified': False,
        'root_admission': None, 'new_training_actual': None, 'same_target_endpoint_acceptance': None}
    audit.equal(result, expected, 'Entire original reference result including all null/false scope fields')
    observer = {'schema': 'ndu.joint-validation.call-observer.v1', 'forward': forward_observer,
        'reverse': [{'index': 0, 'theta': reference['theta'],
                     'reverse_sha256': hashlib.sha256(W.canonical(result['reverse'])).hexdigest()}],
        'observer_semantics': 'original_called_once_same_arguments_and_original_return'}
    audit.equal(W.parse(files['CALL_OBSERVER.json']), observer, 'Complete original call-to-return observation')
    raw_lines = files['JVP_ROOT_WITNESSES.jsonl']
    audit.check(raw_lines.endswith(b'\n') and len(raw_lines.splitlines()) == 40,
                'Exactly forty complete JSONL root records with terminal newline')
    root_records = []
    for raw in raw_lines.splitlines():
        audit.check(0 < len(raw) <= 32768, 'Finite full root observer line')
        root_records.append(W.parse(raw))
    roots = {'schema': 'ndu.joint-validation.jvp-root-observer.v1', 'records': root_records,
             'observer_semantics': 'call_original_once_save_original_return_no_new_root'}
    passes = {'schema': 'ndu.joint-validation.jvp-originals.v1',
              'passes': [W.parse(files['JVP_' + str(i).zfill(2) + '.json']) for i in range(4)]}
    jvp_comparisons = D.inspect(model, reference, passes, roots, gradient, audit)
    loc = W.parse(files['LOCAL_INTERFACES.json'])
    local_checks = L.inspect(local_input, loc, audit)
    negative = N.inspect(W.parse(files['NEGATIVE_MUTATIONS.json']), result, loc, audit)
    call_counts = {'forward': 17, 'reverse': 1, 'sqrt_intervals': 255, 'jvp': 4, 'jvp_scalar_roots': 40,
                   'law16': 2, 'law_vjp': 1, 'exposure_vjp': 1, 'softmax_seed': 2}
    summary = {'schema': 'ndu.joint-validation.producer-result.v1', 'passed': True,
        'call_counts': call_counts, 'graph_nodes': 10, 'graph_edges': 11, 'negative_mutations': 8,
        'finite_differences': 8, 'reference_root_value': result['value'], 'reference_gradient': result['gradient'],
        'parent_source_manifest': '8cd860734a7916d6ecab40a86a6be08f38075dde56ad225e04f1011471b11486',
        'independent_whole_saved_admission': None, 'runtime_admission': None,
        'actual_model_gradient_qualified': False, 'actual_training': None,
        'same_target_endpoint_acceptance': None, 'all_original_math_bytes_unchanged': True,
        'directional_overlap_is_only_necessary': True, 'old_DS_or_W_result_reclassified': False}
    audit.equal(W.parse(files['RESULT.json']), summary, 'Full producer result, no fabricated whole-reader result')
    audit.check(audit.roots == 295 and len(audit.targets) == 8, 'All finite roots and negative targets consumed')
    return {'schema': 'ndu.joint-validation.whole-saved-result.v1', 'passed': True,
        'positive_relations': audit.count, 'root_square_witnesses': audit.roots,
        'forward_passes': 17, 'forward_nodes': 170, 'forward_risk_rows': 85,
        'reverse_nodes': 10, 'reverse_edges': 11, 'raw_moment_jvp_passes': 4,
        'finite_differences': 8, 'negative_cases': 8, 'all_negative_cases_rejected': True,
        'fd_necessary_overlaps': fd_overlaps, 'jvp_necessary_comparisons': jvp_comparisons,
        'local_checks': local_checks, 'original_value': result['value'], 'original_gradient': result['gradient'],
        'independent_reader_root_searches': 0, 'producer_imports': False, 'actual_model_gradient_qualified': False,
        'actual_training': None, 'same_target_endpoint_acceptance': None, 'runtime_admission': None,
        'directional_overlap_alone_proves_gradient': False, 'root_admission': None}, negative
