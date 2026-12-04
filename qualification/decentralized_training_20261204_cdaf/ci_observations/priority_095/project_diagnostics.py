#!/usr/bin/env python3
"""Read-only scalar projection of retained CI results; never runs native tests."""
import argparse
import hashlib
import json
from pathlib import Path


def project(root):
    def read(name):
        return json.loads((root / name).read_text())

    history = read('extracted/history-native/manifest.json')
    service = read('extracted/from-zero-native/manifest.json')
    report = read('extracted/from-zero-native/confirmation/report.json')
    records = []
    for line in (root / 'extracted/history-native/history.log').read_text().splitlines():
        if line.startswith('{'):
            records.append(json.loads(line))
    exits = {r.get('schema'): r for r in records if 'schema' in r}
    server = exits['native-ancestry-public-server-exit-evidence-v1']
    sync = exits['native-ancestry-independent-sync-exit-evidence-v1']
    completed = sync['failure_location']['completed_import_calls']
    progress = [r for r in records if r.get('kind') == 'independent-native-fullsync-progress']
    windows = [dict(from_height=a['height'], to_height=b['height'],
                    elapsed_ns=b['elapsed_ns']-a['elapsed_ns'],
                    pages_per_second=(b['height']-a['height'])*1e9/(b['elapsed_ns']-a['elapsed_ns']))
               for a, b in zip(progress, progress[1:])]
    phases = []
    for phase in report['phases']:
        rows = []
        for row in phase['independent_history_page_replay']:
            obs = row['native_import_observation']
            kernel = obs['kernel_cpu_observation']
            kernel_rows = []
            for interval in kernel['records']:
                delta = interval['whole_parent_delta']
                kernel_rows.append({
                    'phase': interval['phase'], 'packet_index': interval['packet_index'],
                    'native_accepted': interval['native_accepted'],
                    'qualification_error': interval['qualification_error'],
                    'whole_parent_delta': delta,
                })
            row_copy = {key: value for key, value in row.items()
                        if key != 'native_import_observation'}
            row_copy['started_page_phases'] = [p for p in obs['phases'] if p['started']]
            row_copy['packets'] = [dict(packet_index=p['packet_index'],
                                        phases=[s for s in p['phases'] if s['started']])
                                    for p in obs['packets']]
            row_copy['host_checks'] = obs['host_checks']
            row_copy['host_checkpoint_attribution'] = obs['host_checkpoint_attribution']
            row_copy['native_attribution'] = obs['native_attribution']
            row_copy['kernel_intervals'] = kernel_rows
            row_copy['kernel_scope'] = kernel['counter_scope']
            row_copy['kernel_all_intervals_qualified'] = kernel['all_observed_intervals_qualified']
            row_copy['cpu_intervals_are_nested_not_additive'] = obs['cpu_intervals_are_nested_not_additive']
            row_copy['host_cpu_is_full_worker_cpu'] = obs['host_cpu_is_full_worker_cpu']
            rows.append(row_copy)
        keep = ['mode', 'requested_window_ns', 'business_started_ns',
                'client_confirmation_latency_ns', 'client_confirmed_before_original_window_end',
                'client_confirmed_transactions', 'finite_business_target_met',
                'full_native_state_equal', 'invariant_target_met', 'no_attack_accepted',
                'receiver_matches_valid_honest_prefix', 'verification_errors',
                'maximum_honest_head_gap_ns', 'honest_head_successes_in_window',
                'completed_false_calls_before_business', 'completed_false_calls_at_confirmation',
                'initial_meter', 'final_meter', 'honest_submissions', 'honest_history']
        item = {key: phase[key] for key in keep}
        item['independent_history_page_replay'] = rows
        phases.append(item)
    return {
        'schema': 'retained-priority-ci-readonly-projection-v1',
        'source_commit': '0952922ecb156c402fcbe12b502f814e95596b95',
        'workflow_id': 47285912190,
        'new_native_executions': 0,
        'history': {
            'job_id': 144882411124, 'artifact_id': 15821016719,
            'manifest_failures': history['failures'],
            'actual_process': history['process'],
            'server_exit': server, 'sync_error': sync['sync_error'],
            'failure_location': sync['failure_location'],
            'whole_test_elapsed_ns_at_sync_return': sync['elapsed_ns'],
            'required_single_packet_pages': 4105,
            'remaining_successful_import_returns': 4105-completed,
            'progress': progress, 'progress_windows': windows,
            'constant_rate_ratio_target_to_observed': 4105/completed,
            'constant_rate_ratio_is_not_a_performance_guarantee': True,
            'null_durable_commit_count_is_not_zero': True,
        },
        'service': {
            'job_id': 144882411257, 'artifact_id': 15818842470,
            'manifest_failures': service['failures'],
            'all_named_tests_passed': service['all_named_tests_passed'],
            'native_invocations': service['terminal']['native_invocations'],
            'acceptance_stages': service['terminal']['acceptance_stages'],
            'raw_report_sha256': hashlib.sha256((root / 'extracted/from-zero-native/confirmation/report.json').read_bytes()).hexdigest(),
            'phases': phases,
        },
        'interpretation_limits': [
            'Preparation and Host readiness do not establish business acceptance.',
            'History successful import return count is not a separately observed durable commit count.',
            'The seven submits succeeded; independent replay failed on the third page work phase.',
            'Parent cpu.stat deltas include all descendants and cannot be attributed exclusively to importer or attacker.',
            'Nested phase and Host measurements must not be added; throttled_usec is not exclusive wall delay.',
            'No native test, model inference, training, or target relaxation is performed by this script.',
        ],
    }


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--root', type=Path, default=Path(__file__).resolve().parent)
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    result = json.dumps(project(args.root), ensure_ascii=False, indent=2, sort_keys=True) + '\n'
    if args.output:
        args.output.write_text(result)
    else:
        print(result, end='')
