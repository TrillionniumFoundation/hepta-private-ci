"""Aggregate retained results only. No optimizer, model, or candidate selection."""
import csv
import hashlib
import json
import math
from pathlib import Path
from fractions import Fraction
import time
import numpy as np

BASE = Path(__file__).resolve().parent
SCIENCE = BASE / 'collected/extracted/science'
FAMILIES = ['full_direct', 'full_Adam', 'row_direct', 'row_Adam']

def read(path):
    return json.loads(path.read_text())

def fraction(obj):
    return Fraction(int(obj['numerator']), int(obj['denominator']))

def write(path, obj):
    payload = json.dumps(obj, ensure_ascii=False, indent=2, allow_nan=False)
    with path.open('x') as stream:
        stream.write(payload + '\n')

def metrics_gain(split, state):
    return 100 * (split['metrics'][state]['BA'] - split['metrics']['source']['BA'])

def main():
    start = time.process_time(); wall = time.perf_counter()
    result = read(SCIENCE / 'RESULT.json'); rows = []; diagnostics = []
    common_cpu = common_wall = own_cpu = own_wall = 0.
    for name in ['PUBLIC_INPUT_PREPARATION.json', 'TORCH_QUALIFICATION.json']:
        part = read(SCIENCE / name); common_cpu += part['CPU_seconds']; common_wall += part['wall_seconds']
    for case in result['cases']:
        folder = SCIENCE / case['case']; fit = read(folder / 'FIT_RESULT.json')
        common = read(folder / 'COMMON_INPUT_RECEIPT.json')
        common_cpu += common['CPU_seconds'] + fit['common_statistics_CPU_seconds']
        common_wall += common['wall_seconds']
        stats = read(folder / 'EXACT_STATISTICS.json')
        G = np.asarray([[float(fraction(v)) for v in line] for line in stats['G_exact']])
        N = np.asarray([[float(fraction(v)) for v in line] for line in stats['N_exact']])
        C = float(fraction(stats['C_exact'])); R = case['radius']['radius']
        for split in ['repair', 'validation', 'exposed_test_repeat']:
            source = case[split]['metrics']['source']['physical_cost']
            common_cpu += source['CPU_seconds']; common_wall += source['wall_seconds']
        for name in FAMILIES:
            item = fit['candidates'][name]; a = item['fit']; chosen = case['choices'][name]['selected_state']
            cost = {'fit_CPU': a['CPU_seconds'], 'fit_wall': a['wall_seconds'],
                    'durable_CPU_in_fit': a.get('progress_callback_CPU_seconds_included', 0.),
                    'durable_wall_in_fit': a.get('progress_callback_wall_seconds_included', 0.),
                    'verification_CPU': item['exact_verification']['CPU_seconds'],
                    'verification_wall': item['exact_verification']['wall_seconds'],
                    'save_CPU': item['artifact_save_CPU_seconds'], 'save_wall': item['artifact_save_wall_seconds']}
            for split in ['repair', 'validation', 'exposed_test_repeat']:
                physical = case[split]['metrics'][name]['physical_cost']
                cost[split + '_CPU'] = physical['CPU_seconds']; cost[split + '_wall'] = physical['wall_seconds']
            cost['fit_CPU_minus_measured_callback'] = cost['fit_CPU'] - cost['durable_CPU_in_fit']
            cost['fit_wall_minus_measured_callback'] = cost['fit_wall'] - cost['durable_wall_in_fit']
            cost['attributed_CPU'] = sum(cost[k] for k in ['fit_CPU','verification_CPU','save_CPU','repair_CPU','validation_CPU','exposed_test_repeat_CPU'])
            cost['attributed_wall'] = sum(cost[k] for k in ['fit_wall','verification_wall','save_wall','repair_wall','validation_wall','exposed_test_repeat_wall'])
            own_cpu += cost['attributed_CPU']; own_wall += cost['attributed_wall']
            record = {'case': case['case'], 'family': name, 'selected': chosen,
                      'accepted': case['choices'][name]['accepted'], 'R': R,
                      'physical_cap': math.sqrt(float(fraction(case['radius']['physical_cap2_exact']))),
                      'stored_norm': item['serialization']['effective_norm_float'],
                      'source_J': C, 'continuous_J': float(fraction(item['continuous_J_exact'])),
                      'continuous_gap': float(fraction(item['continuous_gap_exact'])),
                      'stored_J': float(fraction(item['stored_F32_J_exact'])),
                      'pair_envelope_relative': case['pairs'][name.split('_')[0]]['relative_envelope_float'],
                      'pair_exact_stored_norm_equal': case['pairs'][name.split('_')[0]]['exact_stored_norm_equal'],
                      'cost': cost}
            for split in ['repair', 'validation', 'exposed_test_repeat']:
                record[split] = {'raw_gain_pp': metrics_gain(case[split], name),
                                 'selected_gain_pp': metrics_gain(case[split], chosen),
                                 'raw_paired': case[split]['metrics'][name]['paired'],
                                 'selected_paired': case[split]['metrics'][chosen].get('paired', {'source_correct_lost': 0, 'source_wrong_gained': 0, 'zero_source_correct_loss': True})}
            rows.append(record)
            if item['method'] == 'Adam':
                idx = item['rows']; selected_N = N[idx]
                init = selected_N * (R / np.linalg.norm(selected_N)) * (1 - 2 ** -40)
                init_loss = C + .5 * np.sum(init * (init @ G)) - np.sum(init * selected_N)
                trace = a['trace_not_selectable']; best = min(trace, key=lambda x: (x['loss'], x['step']))
                with np.load(folder / item['artifact'], allow_pickle=False) as bank:
                    D = bank['continuous_delta'].copy()
                gradient = D @ G - selected_N
                tangent = gradient - np.sum(gradient * D) / np.sum(D * D) * D
                diagnostics.append({'case': case['case'], 'domain': name.split('_')[0],
                                    'init_loss_reconstructed_F64': float(init_loss),
                                    'first_retained_step': trace[0], 'minimum_retained_trace': best,
                                    'all_step_training_minimum_known': False,
                                    'reason': 'Only power-of-two trace and final were retained; no best-of-1024 claim.',
                                    'final_loss': record['continuous_J'],
                                    'final_worse_than_init': bool(record['continuous_J'] > init_loss),
                                    'Euclidean_tangent_gradient_norm': float(np.linalg.norm(tangent)),
                                    'diagnostic_only_no_selection_or_new_fitting': True})
    family = []
    for name in FAMILIES:
        own = [x for x in rows if x['family'] == name]
        family.append({'family': name, 'accepted': sum(x['accepted'] for x in own),
                       'mean_selected_validation_gain_pp': sum(x['validation']['selected_gain_pp'] for x in own) / 3,
                       'mean_selected_exposed_test_gain_pp': sum(x['exposed_test_repeat']['selected_gain_pp'] for x in own) / 3,
                       'selected_exposed_test_lost': sum(x['exposed_test_repeat']['selected_paired']['source_correct_lost'] for x in own),
                       'selected_exposed_test_gained': sum(x['exposed_test_repeat']['selected_paired']['source_wrong_gained'] for x in own),
                       'cost_sums': {k: sum(x['cost'][k] for x in own) for k in own[0]['cost']}})
    completion = read(SCIENCE / 'COMPLETION.json')
    costs = {'joint_science_CPU': completion['CPU_seconds'], 'joint_science_wall': completion['wall_seconds'],
             'named_common_CPU': common_cpu, 'named_common_wall_without_statistics': common_wall,
             'attributed_method_CPU': own_cpu, 'attributed_method_wall': own_wall,
             'unattributed_science_CPU': completion['CPU_seconds'] - common_cpu - own_cpu,
             'unattributed_science_wall': completion['wall_seconds'] - common_wall - own_wall,
             'unattributed_includes': ['imports', 'test download and materialization', 'shared radius calculation', 'direct exact lower-bound construction before verification timer', 'unmeasured bookkeeping'],
             'standalone_measured': False,
             'accounting_rule': 'common + own is an attributable lower account, not a measured standalone run; dividing common by four is only accounting, and unattributed costs remain separate.'}
    for entry in family:
        entry['partial_standalone_CPU_account'] = common_cpu + entry['cost_sums']['attributed_CPU']
        entry['partial_common_over_four_CPU_account'] = common_cpu / 4 + entry['cost_sums']['attributed_CPU']
    output = {'schema': 'heptatrader.wsp.matched.summary.v2', 'scope': result['quality_scope'],
              'source_training_updates': 0, 'new_LLM_calls': 0, 'cases': rows, 'families': family,
              'cost_accounting': costs, 'Adam_diagnostics': diagnostics,
              'model_calls_for_analysis': 0, 'optimizer_updates_for_analysis': 0,
              'input_RESULT_SHA256': hashlib.sha256((SCIENCE / 'RESULT.json').read_bytes()).hexdigest(),
              'analysis_CPU_seconds': time.process_time() - start, 'analysis_wall_seconds': time.perf_counter() - wall}
    write(BASE / 'SUMMARY.json', output)
    with (BASE / 'QUALITY_TABLE.csv').open('x', newline='') as stream:
        writer = csv.writer(stream); writer.writerow(['case','family','accepted','R','stored_norm','J','gap','validation_gain_pp','exposed_test_gain_pp','exposed_test_lost','exposed_test_gained','fit_CPU','fit_CPU_minus_callback'])
        for x in rows:
            writer.writerow([x['case'],x['family'],x['accepted'],x['R'],x['stored_norm'],x['continuous_J'],x['continuous_gap'],x['validation']['selected_gain_pp'],x['exposed_test_repeat']['selected_gain_pp'],x['exposed_test_repeat']['selected_paired']['source_correct_lost'],x['exposed_test_repeat']['selected_paired']['source_wrong_gained'],x['cost']['fit_CPU'],x['cost']['fit_CPU_minus_measured_callback']])
    print(json.dumps({'families': family, 'cost_accounting': costs, 'Adam_final_worse_than_initial': sum(x['final_worse_than_init'] for x in diagnostics)}))

if __name__ == '__main__':
    main()
