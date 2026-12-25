"""One readonly audit of the complete theta interval for a frozen root family."""
from fractions import Fraction as F
from pathlib import Path
import hashlib
import json
import struct
import zipfile
import core
import pmf_codec

LAWS = ('learned_exact', 'archived_independent')
LABELS = ('e6', 'safe', 'global')
PAIRS = (('candidate', 'e6'), ('safe', 'e6'), ('global', 'e6'), ('candidate', 'safe'))


def execute(root, protocol, state, phase):
    prior = json.loads((root / 'PRIOR_PROTOCOL.json').read_text())
    expected = json.loads((root / 'PRIOR_RESULT.json').read_text())
    parameter = (root / 'MIX_Q48.f64le').read_bytes()
    k_float, = struct.unpack('<d', parameter)
    if F(k_float) != protocol['frozen_k']: raise ValueError('frozen control parameter changed')
    q = F(protocol['frozen_k'], 1 << 48)
    phase('decode_six_saved_complete_PMFs', {'PMF_decodes': [0, 6]})
    data = {}
    with zipfile.ZipFile(root / 'INPUT.private.zip') as archive:
        if len(archive.namelist()) != 6 or set(archive.namelist()) != set(prior['PMFS']):
            raise ValueError('closed six-PMF archive mismatch')
        for name, identity in prior['PMFS'].items():
            raw = archive.read(name)
            if {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()} != identity:
                raise ValueError('saved PMF identity changed')
            data[name] = pmf_codec.pmf(raw)
    state['saved_PMFS_decoded'] = 6
    endpoints = {label: {law: data[law + '_' + label + '.bin'] for law in LAWS} for label in LABELS}
    endpoints['candidate'] = {law: core.mix(endpoints['global'][law], endpoints['safe'][law], q) for law in LAWS}
    phase('four_exact_law_envelopes', {'affine_models': [0, 4], 'line_pair_intersections': [0, 112]})
    models = {label: core.model(x[LAWS[0]], x[LAWS[1]]) for label, x in endpoints.items()}
    points = core.partition(models)
    queries = sorted(set(points + [core.checked((a + b) / 2) for a, b in zip(points, points[1:])]))
    state['partition_points'] = len(points)
    state['reference_query_points'] = len(queries)
    state['expected_tail_crosschecks'] = len(models) * len(queries)
    if state['expected_tail_crosschecks'] > 908: raise ValueError('frozen finite comparison count exceeded')
    state['tail_crosschecks_completed'] = 0
    for start in range(0, len(queries), 16):
        batch = queries[start:start + 16]
        phase('independent_tail_crosschecks', {'affine_queries': [0, len(batch) * 4], 'tail_fills': [0, len(batch) * 4]})
        for theta in batch:
            for label, m in models.items():
                envelope = core.value(m, theta)
                tail = core.tail_fill(*core.mix(endpoints[label][LAWS[0]], endpoints[label][LAWS[1]], theta))
                if envelope != tail: raise ValueError('min-threshold and sorted-tail calculations disagree')
                state['tail_crosschecks_completed'] += 1
    phase('original_two_endpoint_identity', {'original_endpoint_metric_hash_checks': [0, 24]})
    checks = 0
    for theta, law in [(F(0), LAWS[1]), (F(1), LAWS[0])]:
        selected = core.value(models['candidate'], theta)
        for reference in ['selected', 'deltas_vs_E6', 'deltas_vs_safe']:
            if reference == 'selected': values = selected
            else:
                label = 'e6' if reference == 'deltas_vs_E6' else 'safe'
                parent = core.value(models[label], theta)
                values = {key: selected[key] - parent[key] for key in selected}
            for key, value in values.items():
                if pmf_codec.record(value) != expected['metrics'][law][reference][key]:
                    raise ValueError('original endpoint metric identity changed')
                checks += 1
    state['original_endpoint_metric_hash_checks'] = checks
    phase('all_theta_relative_metrics', {'complete_relative_comparisons': [0, 4]})
    comparisons = {a + '_minus_' + b: core.compare(models[a], models[b], points) for a, b in PAIRS}
    phase('absolute_worst_case_J', {'model_queries': [0, 4 * len(points)]})
    absolute = {}
    for label, model in models.items():
        rows = [{'theta': theta, **core.value(model, theta)} for theta in points]
        absolute[label] = {'minimum_J': min(rows, key=lambda row: (row['J'], row['theta'])),
                           'maximum_CVaR': max(rows, key=lambda row: (row['CVaR'], -row['theta']))}
    phase('registered_common_threshold_corners', {'exact_tail_probability_checks': [0, 6]})
    corners = []
    for control in [F(0), q]:
        for theta, law in [(F(0), LAWS[1]), (F(1), LAWS[0])]:
            pmf, _ = core.mix(endpoints['global'][law], endpoints['safe'][law], control)
            corners.append({'q': control, 'theta': theta, **core.threshold(pmf, F(1))})
    parent_corners = [{'theta': theta, **core.threshold(endpoints['e6'][law][0], F(21, 20))}
                      for theta, law in [(F(0), LAWS[1]), (F(1), LAWS[0])]]
    common = {'candidate_eta1_rectangle': corners, 'parent_eta21_over20': parent_corners,
              'candidate_rectangle_proved': all(row['CVaR_minimizing_threshold'] for row in corners),
              'parent_interval_proved': all(row['CVaR_minimizing_threshold'] for row in parent_corners),
              'rectangle': {'q': [F(0), q], 'theta': [F(0), F(1)]},
              'reason': 'tail probabilities are bilinear in q,theta and affine for the parent'}
    state['completed_relative_comparisons'] = len(comparisons)
    state['completed_common_threshold_checks'] = 6
    if state['tail_crosschecks_completed'] != state['expected_tail_crosschecks'] or checks != 24:
        raise ValueError('incomplete exact finite audit')
    certificate = {'models': models, 'partition': points, 'q': q, 'comparisons': comparisons,
                   'absolute': absolute, 'common_threshold': common}
    state['findings'] = {'fixed_k': protocol['frozen_k'], 'q': q,
                         'comparisons': comparisons, 'absolute': absolute, 'common_threshold': common}
    return certificate
