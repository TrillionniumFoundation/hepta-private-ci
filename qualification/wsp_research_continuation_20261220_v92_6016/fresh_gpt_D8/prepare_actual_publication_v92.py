"""Data-only publication projections of the completed and once-audited D8.
No target, editor, DAG, score, or audit execution. No large artifact copying.
"""
import hashlib
import json
import os
from pathlib import Path

BASE = Path(__file__).resolve().parent
RAW = BASE / 'actual_colab_retained'
PUBLIC = BASE / 'public_actual_v92'
PREFIX = 'qualification/wsp_research_continuation_20261220_v92_6016/fresh_gpt_D8'


def read(p):
    return json.loads(p.read_text())


def identity(p):
    b = p.read_bytes()
    return {'bytes': len(b), 'sha256': hashlib.sha256(b).hexdigest()}


def fresh(p, x):
    with p.open('xb') as f:
        f.write((json.dumps(x, ensure_ascii=False, sort_keys=True, indent=2)+'\n').encode())
        f.flush()
        os.fsync(f.fileno())


def main():
    PUBLIC.mkdir(exist_ok=False)
    audit = read(RAW/'independent_audit_v1/RESULT.json')
    result = read(RAW/'artifacts/RESULT.json')
    costs = read(RAW/'artifacts/COSTS.json')
    outer = read(RAW/'artifacts/CLOUD_PROCESS.json')
    install = read(RAW/'artifacts/INSTALL.json')
    interactions = read(RAW/'independent_audit_v1/INDEPENDENT_INTERACTIONS.json')
    transfer = read(RAW/'export/TRANSFER_VERIFIED.json')
    config = read(BASE/'CONFIG_D8_FROZEN.json')
    record = read(RAW/'export/COLLECTED_ROUTER_RECORD_CANONICAL.json')
    history_path = BASE.parent/'wsp_D8_desktop_fallback_v91/recovery_v3/public_failure_v3/COSTS_SCOPED.json'
    history = read(history_path)
    assert audit['complete'] and audit['checks_completed'] == 478 and not audit['failure']
    assert result['completed'] and result['selected_best_mask'] is None
    assert record['state'] == 'COLLECTED' and record['receipts']['release']['phase'] == 'released'
    assert record['effects']['release']['status'] == 'confirmed'
    masks = config['protocol']['arms']['fixed_order']
    formats = config['protocol']['data']['formats']
    rows = []
    for m in masks:
        rows.append({
            'mask': m, 'word_changes': audit['budgets'][m]['word_changes'],
            'L2_display': audit['budgets'][m]['l2_approx_for_display_only'],
            'L2_squared_exact': audit['budgets'][m]['l2_squared_exact'],
            'PPL': audit['PPL'][m]['saved_perplexity'],
            'formats': {f: {
                'rows': audit['primary_scores'][m+'/'+f]['rows'],
                'author_correct': audit['primary_scores'][m+'/'+f]['correct'],
                'strict_firstline_exact': audit['strict_scores'][m+'/'+f]['strict_firstline_exact'],
                'strict_fullgeneration_exact': audit['strict_scores'][m+'/'+f]['strict_fullgeneration_exact'],
            } for f in formats},
        })
    phase_groups = {}
    for p in costs['phases']:
        n = p['name']
        if '/assignment_and_complete_support_validation' in n:
            g = 'eight_assignment_and_support_verification'
        elif '/restored_full_parameter_identity' in n:
            g = 'eight_restored_full_hashes'
        elif n.endswith('/test114'):
            g = 'all_33_generation_conditions_including_final_restore'
        elif n.endswith('/WikiText24'):
            g = 'all_192_PPL_windows'
        else:
            g = n
        q = phase_groups.setdefault(g, {'phases': 0, 'wall_seconds': 0., 'own_CPU_seconds': 0.})
        q['phases'] += 1
        q['wall_seconds'] += p['wall_seconds']
        q['own_CPU_seconds'] += p['own_cpu_seconds']
    fresh(PUBLIC/'ACTUAL_COSTS_SCOPED.json', {
        'schema': 'wsp-D8-actual-scoped-costs-public-v1',
        'sources': {str(p.relative_to(BASE)) if p.is_relative_to(BASE) else 'historical_desktop_costs': identity(p) for p in [RAW/'artifacts/COSTS.json', RAW/'artifacts/CLOUD_PROCESS.json', RAW/'artifacts/INSTALL.json', RAW/'independent_audit_v1/RESULT.json', history_path]},
        'science_worker': costs,
        'outer_wrapper': {k: outer[k] for k in ['attempts', 'automatic_retries', 'parent_own_cpu_seconds', 'waited_child_rusage_delta', 'whole_wall_seconds_before_artifact_finalization', 'provider_wall_seconds', 'worker_deadline_seconds', 'returncode', 'timeout']},
        'isolated_five_package_install': {k: install[k] for k in ['automatic_retries', 'dependency_resolution', 'global_environment_modified', 'passed', 'pip_version', 'provider_torch_numpy_preserved', 'returncode', 'supervisor_cpu_seconds', 'versions_from_report', 'waited_child_rusage_delta', 'wall_seconds']},
        'actual_official_wheel_identities': audit['cloud_preparation']['five_actual_wheels'],
        'phase_groups_from_original_records': phase_groups,
        'historical_failed_desktop_preparation_and_metadata_known_totals': history['extended_known_totals'],
        'historical_failed_setup_target_calls': 0, 'historical_failed_setup_scientific_arms': 0,
        'current_plus_historical_known_application_payload_bytes_excluding_pip_and_control': history['extended_known_totals']['application_payload_bytes'] + costs['downloads']['completed_bytes'],
        'current_plus_historical_known_logical_HTTP_excluding_pip_redirects_provider_and_control': history['extended_known_totals']['logical_HTTP_requests_started'] + costs['downloads']['attempts'],
        'single_independent_audit': {k: audit[k] for k in ['own_cpu_seconds', 'wall_seconds', 'peak_rss_KiB', 'initial_input_identity_hash_bytes', 'new_target_calls', 'new_editor_calls', 'new_DAG_executions', 'network_calls']},
        'archive_byte_verification': {k: transfer[k] for k in ['local_verification_own_CPU_seconds', 'local_verification_wall_seconds', 'archive_bytes', 'original_bytes', 'original_files_verified']},
        'accounting_rules': [
            'Phase walls are components of worker wall; do not add them to worker wall.',
            'Pip wall/supervisor CPU are nested in worker; outer waited child CPU includes reaped pip descendants.',
            'Historical phase-wall sum is not end-to-end elapsed or exclusive GPU time.',
            'Host forward-hook durations are asynchronous; no GPU kernel-time claim.',
            'Public GET byte totals exclude pip/redirect/wire/controller/editor traffic.',
            'No equal-total-discovery-cost or GPU-speed superiority claim.',
        ],
        'unknown_not_zero': ['GPU kernel seconds', 'provider monetary charge', 'historical editor tokens and monetary cost', 'control/research/review model tokens', 'pip HTTP count and transferred wheel bytes', 'wire retransmissions/redirect traffic', 'whole-project elapsed/cost'],
    })
    fresh(PUBLIC/'ACTUAL_CONTROL_PROVENANCE.json', {
        'schema': 'wsp-D8-actual-normal-control-public-projection-v1',
        'raw_record_projection_not_full_router_record': True,
        'state': record['state'], 'provider': record['provider'],
        'release_phase': record['receipts']['release']['phase'],
        'release_effect_status': record['effects']['release']['status'],
        'runtime_submit_attempts': record['receipts']['release']['runtime_submit_attempts'],
        'kernel_submit_attempts': record['receipts']['release']['kernel_submit_attempts'],
        'release_submit_attempts': record['receipts']['release']['release_submit_attempts'],
        'actual_spec': record['receipts']['release']['actual_spec'],
        'resource_contract': record['receipts']['release']['resource_contract'],
        'reviewed_cloud': identity(BASE/'CLOUD_PROGRAM_D8.py'),
        'reviewed_config': identity(BASE/'CONFIG_D8_FROZEN.json'),
        'raw_collected_record_identity': identity(RAW/'export/COLLECTED_ROUTER_RECORD_CANONICAL.json'),
        'archive_original_identity': {'bytes': transfer['archive_bytes'], 'sha256': transfer['archive_sha256']},
        'normal_artifact_names': list(config['artifacts']),
        'complete_original_scientific_artifacts': len(config['artifacts']), 'complete_runner_logs': 2,
        'byte_verification': {k: transfer[k] for k in ['passed', 'acknowledged_chunks', 'archive_crc_passed', 'archive_members', 'original_bytes', 'original_files_verified', 'all_normal_collection_hashes_match', 'existing_small_artifacts_byte_equal', 'release_confirmed_before_export']},
        'offline_retention': 'One local transport outage and a zero-byte status save are retained privately. Original RPC data was cached and later fsynced; no scientific or export replay.',
        'excluded': ['account/name/identity hash', 'provider endpoint/kernel ID', 'full router/control objects', 'raw user home paths', 'credentials', 'SQLite'],
        'completion_is_not_candidate_quality_acceptance': True,
    })
    fresh(PUBLIC/'COMPACT_ACTUAL_RESULT.json', {
        'schema': 'wsp-D8-compact-actual-result-v1', 'scientific_key': config['key'], 'completed': True,
        'collection': {'state': 'COLLECTED', 'release_phase': 'released', 'release_effect_status': 'confirmed'},
        'bit_order': ['gate', 'up', 'down'], 'all_eight_arms': rows,
        'MOBIUS_all_seven_terms_all_three_metrics': interactions['counts'],
        'continuous_saved_loss_and_PPL_interactions': interactions['saved_loss_and_PPL'],
        'full_candidate_identity': config['protocol']['frozen_input_identities']['CANDIDATE_2688.f32le'],
        'program_identity': config['protocol']['frozen_input_identities']['CANDIDATE_PROGRAM.json'],
        'parent_support_identity': config['protocol']['frozen_input_identities']['ORIGINAL_2688.f32le'],
        'restoration': result['final_behavior_restoration'],
        'original_B_failure_not_revised': result['original_B_failure_not_revised'],
        'selected_best_mask': None, 'candidate_acceptance_performed': False,
        'new_editor_calls': 0, 'new_DAG_calls': 0, 'backwards': 0, 'optimizer_steps': 0,
        'operations': audit['operations'], 'actual_worker_wall_seconds': costs['worker_wall_seconds'],
        'audit': {'complete': True, 'checks': audit['checks_completed'], 'source': identity(BASE/'offline_audit_cloud/audit_saved_d8_cloud.py'), 'result': identity(RAW/'independent_audit_v1/RESULT.json'), 'one_dispatch': True, 'new_target_calls': 0},
        'original_result': identity(RAW/'artifacts/RESULT.json'),
        'archive': {'bytes': transfer['archive_bytes'], 'sha256': transfer['archive_sha256']},
        'scope': ['Same 114 exposed countries; post-B diagnostic protocol fixed before D8 target calls.', 'Known layer14/unit4234; no whole-network localization.', 'Subset supports/norms differ; no equal-norm or total-discovery-cost comparison.', 'No source/score/candidate repair, blind holdout or production adoption.', 'All eight diagnostics retained; original B failure unchanged.'],
    })
    fresh(PUBLIC/'AUDIT_TERMINAL_PUBLIC.json', read(RAW/'audit_control/AUTHORITATIVE_TERMINAL.json'))
    fresh(PUBLIC/'PRIVATE_EXCLUSIONS.json', {
        'schema': 'wsp-D8-public-exclusions-v1', 'scientific_artifacts_exact_original_bytes': True,
        'scientific_container_paths_and_model_module_provenance_retained': True,
        'not_public': ['raw host control/router records', 'account identities and provider connection endpoints', 'binary transfer envelopes', 'databases/credentials', 'unrelated private checkpoints or C quality', 'complete prior Library archives'],
        'private_archive_contains_control_receipts_and_failed_preparation_history': True,
    })
    pairs = []
    def add(p, dest=None):
        pairs.append((p, dest or p.relative_to(BASE).as_posix()))
    for name in ['RESULT_REPORT_ZH.md', 'prepare_actual_publication_v92.py', 'SOURCE_FREEZE.json', 'BASE_PROVENANCE.json', 'PROTOCOL_FROZEN.json', 'PROTOCOL_REVIEW_ZH.md', 'BUDGET_DERIVATION.json', 'CONFIG_D8_FROZEN.json', 'CLOUD_PROGRAM_D8.py', 'cloud_wrapper_D8.py', 'D8_FINAL_FROM_ACTUAL_B.diff', 'DIAGNOSTIC_INTERPRETATION_ZH.md', 'ROOT_SOURCE_ACCEPTANCE.json']:
        add(BASE/name)
    for p in sorted((BASE/'source').glob('*.py')):
        add(p)
    for name in ['QUALIFICATION_SOURCE_PINS.json', 'run_once.py', 'test_d8_finite.py']:
        add(BASE/'qualification'/name)
    for name in ['RESULT.json', 'STATUS.json', 'STDERR.bin', 'STDOUT.bin']:
        add(BASE/'qualification_v1'/name)
    for directory in ['artifacts', 'logs', 'independent_audit_v1', 'figures']:
        for p in sorted((RAW/directory).iterdir()):
            if p.is_file():
                add(p)
    for name in ['audit_saved_d8_cloud.py', 'SOURCE_FREEZE.json', 'DECLARED_PREPARATION_METHOD.txt', 'DESKTOP_TO_ORIGINAL_CLOUD_AUDITOR.diff', 'UNCHANGED_PURE_LOGIC_AST_PROOF.json', 'AUDIT_PROTOCOL_PRE_CLOUD_RESULT_ZH.md', 'ROOT_POST_CLOUD_SOURCE_REVIEW.json', 'plot_all_eight_audited.py', 'PLOT_SOURCE_PROPOSAL.json']:
        add(BASE/'offline_audit_cloud'/name)
    # Failure V3 is published separately by root; include its scoped cost original
    # once here as a reproducible accounting source, not a second failure report.
    add(history_path, 'historical_preparation/COSTS_SCOPED.json')
    for p in sorted(PUBLIC.iterdir()):
        if p.is_file():
            add(p)
    entries = [{'source': str(p), 'destination': d, 'repository_relative_path': PREFIX+'/'+d, **identity(p)} for p,d in pairs]
    assert len({e['destination'] for e in entries}) == len(entries)
    fresh(PUBLIC/'PUBLICATION_INDEX.json', {
        'schema': 'wsp-D8-publication-index-v1', 'report': '../RESULT_REPORT_ZH.md',
        'compact': 'COMPACT_ACTUAL_RESULT.json', 'private_router_and_account_data_excluded': True,
        'all_32_original_scientific_files_exact': True,
        'artifacts': [{k:e[k] for k in ['destination', 'bytes', 'sha256']} for e in entries],
        'index_itself_not_self_hashed': True, 'file_count_excluding_this_index': len(entries),
        'bytes_excluding_this_index': sum(e['bytes'] for e in entries),
        'scientific_result': 'All eight diagnostic arms complete; no replacement candidate selected; original B failure retained.',
    })
    p = PUBLIC/'PUBLICATION_INDEX.json'
    entries.append({'source': str(p), 'destination': 'public_actual_v92/PUBLICATION_INDEX.json', 'repository_relative_path': PREFIX+'/public_actual_v92/PUBLICATION_INDEX.json', **identity(p)})
    white = {
        'schema': 'wsp-D8-actual-public-git-whitelist-v1', 'git_repository': 'hepta-private-ci',
        'git_publisher': 'root_only', 'proposed_repository_prefix': PREFIX,
        'files': entries, 'file_count': len(entries), 'total_files': len(entries), 'total_bytes': sum(e['bytes'] for e in entries),
        'no_duplicate_public_tree_created': True, 'private_exclusions': 'public_actual_v92/PRIVATE_EXCLUSIONS.json',
        'scientific_or_audit_reruns_in_this_packaging': 0,
    }
    fresh(BASE/'PUBLIC_ACTUAL_WHITELIST_V92.json', white)
    print(json.dumps({'report': identity(BASE/'RESULT_REPORT_ZH.md'), 'compact': identity(PUBLIC/'COMPACT_ACTUAL_RESULT.json'), 'whitelist': identity(BASE/'PUBLIC_ACTUAL_WHITELIST_V92.json'), 'files': len(entries), 'bytes': white['total_bytes'], 'new_target_calls': 0, 'new_audit_calls': 0}))


if __name__ == '__main__':
    main()
