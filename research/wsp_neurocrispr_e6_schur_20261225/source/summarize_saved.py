"""Aggregate the immutable E6 records; no Actor, policy solve or optimizer."""
import csv
import gzip
import hashlib
import json
import os
from pathlib import Path
import resource
import time

ROOT = Path(__file__).resolve().parent
OUT = ROOT / 'public'


def pin(path):
    raw = path.read_bytes()
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def put(name, obj):
    raw = (json.dumps(obj, sort_keys=True, indent=2, ensure_ascii=False, allow_nan=False) + '\n').encode()
    with (OUT / name).open('xb') as stream:
        stream.write(raw); stream.flush(); os.fsync(stream.fileno())


def main():
    cpu, wall = time.process_time(), time.monotonic()
    OUT.mkdir(mode=0o700)
    result = json.loads((ROOT / 'run/RESULT.json').read_text())
    if result['completed'] is not True:
        raise ValueError('completed immutable experiment required')
    aggregates = json.loads((ROOT / 'run/AGGREGATES.json').read_text())
    diagnostics = [json.loads(x.read_text()) for x in sorted((ROOT / 'run/diagnostics').glob('*.json'))]
    selection = json.loads((ROOT / 'run/SELECTION.json').read_text())
    groups = {}
    for role in ['calibration', 'audit']:
        groups[role] = {}
        for split in ['iid', 'ood']:
            rows = [x for x in diagnostics if x['role'] == role and x['split'] == split]
            if len(rows) != 8:
                raise ValueError('fixed eight-world group incomplete')
            groups[role][split] = {}
            for arm in rows[0]['arms']:
                items = [x['arms'][arm] for x in rows]
                count = sum(x['states'] for x in items)
                groups[role][split][arm] = {
                    'states': count,
                    'state_weighted_output_MSE': sum(x['states'] * x['output_MSE'] for x in items) / count,
                    'maximum_output_absolute_error': max(x['output_max_abs_error'] for x in items),
                    'maximum_belief_absolute_error': max(x['belief_max_abs_error'] for x in items),
                    'unweighted_action_changes': sum(x['masked_action_changes'] for x in items),
                    'strict_observed_margin_states': sum(x['strict_observed_margin_states'] for x in items),
                }
    public_selection = {
        'schema': 'hepta-schur-selection-aggregate-projection-v1',
        'original_record': pin(ROOT / 'run/SELECTION.json'),
        'Gram_and_weights_excluded': True,
        'calibration_states': selection['calibration_states'],
        'removed_column_prefixes': selection['prefixes'],
        'joint_checks': {str(x['step']): x['joint'] for x in selection['history'] if 'joint' in x},
    }
    action_counts = {}
    names = ['STOP', 'WAIT', 'READ', 'REPAIR', 'SUBMIT_0', 'SUBMIT_1']
    for split in ['iid', 'ood']:
        action_counts[split] = {}
        for path in sorted((ROOT / 'run/audit').glob('*.gz')):
            saved = json.loads(gzip.decompress(path.read_bytes()))
            if saved['split'] != split:
                continue
            base = bytes.fromhex(saved['actions']['parent_f64'])
            for arm, action_hex in saved['actions'].items():
                actions = bytes.fromhex(action_hex)
                if len(actions) != len(base):
                    raise ValueError('saved action-vector length')
                row = action_counts[split].setdefault(arm, {'matrix': [[0]*6 for _ in range(6)], 'states': 0})
                row['states'] += len(base)
                for before, after in zip(base, actions):
                    row['matrix'][before][after] += 1
        for arm, row in action_counts[split].items():
            changed = sum(v for i, values in enumerate(row['matrix']) for j, v in enumerate(values) if i != j)
            if changed != groups['audit'][split][arm]['unweighted_action_changes']:
                raise ValueError('saved diagnostic/action-vector disagreement')
            row['changed_states'] = changed
            row['submission_direction_flips'] = row['matrix'][4][5] + row['matrix'][5][4]
    same_f32 = all(
        row['arms'][arm]['actions_sha256'] == row['arms'][arm[:-3] + 'f32_roundtrip']['actions_sha256']
        for row in diagnostics for arm in row['arms'] if arm.endswith('_f64'))
    all_pass = {arm: all(aggregates[s][law][arm]['empirical_nonregression']
                        for s in ['iid', 'ood'] for law in ['learned', 'independent'])
                for arm in aggregates['iid']['learned'] if not arm.startswith('parent_')}
    put('SAVED_RESULTS_SUMMARY.json', {
        'schema': 'hepta-schur-saved-results-summary-v1',
        'diagnostic_aggregation': groups,
        'selection': public_selection,
        'F64_and_F32_weight_roundtrip_same_actions_in_all_32_worlds': same_f32,
        'all_four_split_law_empirical_gates': all_pass,
        'passing_candidate_count': sum(all_pass.values()),
        'no_new_Actor_DP_gradient_world_calls': True,
        'case_results_are_previously_exposed_archived_data': True,
        'scope': 'Output-head absorption and retention; no fee-feature or terminal-decoder repair, physical compression, production adoption, or new behavior injection.',
    })
    put('ACTION_TRANSITIONS.json', {'schema': 'hepta-schur-saved-action-projection-v1',
        'actions': names, 'rows': 'parent', 'columns': 'candidate',
        'weighting': 'one count per archived state, not policy occupancy', 'splits': action_counts})
    put('SELECTION_PROJECTION.json', public_selection)
    with (OUT / 'root_metric_deltas.csv').open('x', newline='') as stream:
        writer = csv.writer(stream); writer.writerow(['split','law','arm','delta_mean','delta_CVaR95','delta_calls','delta_J','all_constraints'])
        for split, laws in aggregates.items():
            for law, arms in laws.items():
                for arm, row in arms.items():
                    d = row['deltas_vs_parent']
                    writer.writerow([split,law,arm,d['mean']['display'],d['risk']['display'],d['calls']['display'],d['J']['display'],row['empirical_nonregression']])
        stream.flush(); os.fsync(stream.fileno())
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    arms = ['uncompensated_r1_f64','compensated_r1_f64','uncompensated_r4_f64','compensated_r4_f64','uncompensated_r8_f64','compensated_r8_f64']
    labels = ['Naive 1','Schur 1','Naive 4','Schur 4','Naive 8','Schur 8']
    figure, axes = plt.subplots(2, 2, figsize=(13, 8.5), constrained_layout=True)
    for split, color in {'iid':'#2473b5','ood':'#ce5a33'}.items():
        axes[0,0].plot(range(6), [groups['audit'][split][a]['state_weighted_output_MSE'] for a in arms], marker='o', label=split.upper(), color=color)
        for ax, metric in [(axes[0,1],'J'),(axes[1,0],'risk'),(axes[1,1],'calls')]:
            ax.plot(range(6), [aggregates[split]['learned'][a]['deltas_vs_parent'][metric]['display'] for a in arms], marker='o', label=split.upper(), color=color)
    axes[0,0].set_yscale('log'); axes[0,0].set_title('Output retention on archived audit states'); axes[0,0].set_ylabel('Mean squared error (log scale)')
    axes[0,1].set_title('Root objective change: learned law'); axes[0,1].set_ylabel('Delta J; larger is better')
    axes[1,0].set_title('Pooled tail-risk change: learned law'); axes[1,0].set_ylabel('Delta CVaR95; nonpositive required')
    axes[1,1].set_title('Expected call-count change: learned law'); axes[1,1].set_ylabel('Delta calls; nonpositive required')
    for ax in axes.flat:
        ax.set_xticks(range(6), labels, rotation=25); ax.grid(alpha=.2); ax.legend(frameon=False)
        if ax is not axes[0,0]: ax.axhline(0, color='#444444', lw=.8)
    figure.suptitle('E6 checkpoint: better local retention; no candidate passes all frozen constraints', fontsize=13)
    figure.savefig(OUT / 'e6_schur_local_and_global.png', dpi=180)
    figure.savefig(OUT / 'e6_schur_local_and_global.pdf')
    plt.close(figure)
    receipt = {'schema':'hepta-saved-results-analysis-receipt-v1',
        'inputs':{name:pin(ROOT/name) for name in ['run/RESULT.json','run/AGGREGATES.json','run/SELECTION.json']},
        'source':pin(Path(__file__)), 'saved_diagnostic_files':len(diagnostics),
        'new_model_DP_gradient_world_calls':[0,0,0,0],
        'CPU_seconds':time.process_time()-cpu,'wall_seconds':time.monotonic()-wall,
        'outputs':{p.name:pin(p) for p in OUT.iterdir() if p.is_file()}}
    put('ANALYSIS_RECEIPT.json', receipt)
    print(json.dumps({'passing_candidates':sum(all_pass.values()),'F32_same_actions':same_f32,'CPU_seconds':receipt['CPU_seconds'],'wall_seconds':receipt['wall_seconds']},sort_keys=True))


if __name__ == '__main__':
    resource.setrlimit(resource.RLIMIT_CPU,(30,35))
    resource.setrlimit(resource.RLIMIT_AS,(2<<30,2<<30))
    main()
