"""Explicit admission of saved ce2 windows under the original afc plan.

No producer module is imported or run.  Whole collect-archive verification
remains in n7_upstream.  Historical window checks remain identified as the
saved producer's checks, not a new replay of its private archives or codecs.
"""
from pathlib import Path
from pp_io import read, parse, pin, canonical, source, normal, relative, require_archive


def same(value, expected, label):
    if value != expected:
        raise ValueError(label)


def source_admission(source_root, plan):
    root = Path(source_root)
    raw = read(root / 'WINDOW_RECOVERY_ACCEPTANCE.json', 1 << 20)
    policy = parse(raw)
    if policy['schema'] != 'ndu.modal4.n7.actual-window-recovery-acceptance.v1':
        raise ValueError('Explicit actual source amendment')
    original_plan = parse(read(relative(root, policy['plan']['name']), 65536, policy['plan']))
    same(parse(canonical(plan)), original_plan, 'Unmodified actual preselection plan')
    same(plan['value']['producer_source']['sha256'], policy['original_source_sha256'], 'Original afc plan pin')
    old = source(root / 'dependencies/window', policy['original_source_sha256'])
    recovery_root = root / 'dependencies/window_recovery'
    current = source(recovery_root, policy['recovery_source_sha256'])
    lineage_raw = read(recovery_root / 'metadata/RECOVERY_LINEAGE.json', 1 << 20, policy['lineage'])
    lineage = parse(lineage_raw)
    same(lineage['original_source_files'], old, 'Original25 complete identity')
    same(lineage['original_source_manifest_sha256'], policy['original_source_sha256'], 'Original producer identity')
    same(lineage['preparation_plan_identity'], plan['identity'], 'Original plan identity')
    same(lineage['encoder_lock'], plan['value']['encoder_lock'], 'Original encoder preselection lock')
    same(lineage['model_freeze_identity'], plan['value']['model_freeze_identity'], 'Original model/mode freeze')
    for name in ('selection_or_HEAD_recomputed', 'old_once_keys_replayed',
                 'window_rule_model_modes_targets_or_scoring_changed', 'git_publication_before_recovery_execution_claimed'):
        same(lineage[name], False, 'Preserved recovery history: ' + name)
    normals = {}
    for label, item in policy['normals'].items():
        records = {key: {'path': str(relative(root, rec['name'])),
                         **{k: rec[k] for k in ('bytes', 'sha256')}} for key, rec in item['records'].items()}
        normals[label] = normal(records, expected_job=item['job_id'], expected_key=item['normal_key'])
        same(normals[label]['request'], item['request'], 'Exact retained normal request: ' + label)
    receipts = {}
    for label, item in policy['phases'].items():
        value = parse(read(relative(root, item['receipt']['name']), 1 << 20, item['receipt']))
        archive = require_archive(value['archive'])
        args = normals[label]['request']['args']
        arg = lambda name: args[args.index(name) + 1]
        if (value['passed'] is not True or value['error'] is not None
                or value['source_manifest_sha256'] != policy['recovery_source_sha256']
                or value['source_commit'] != policy['execution_source_reference']
                or value['binding_sha256'] != arg('--binding-sha256')
                or value['phase'] != item['phase'] or value['ordinal'] != item['ordinal']
                or arg('--source-manifest') != policy['recovery_source_sha256']
                or arg('--published-commit') != policy['execution_source_reference']
                or arg('--output') != item['root'] or arg('--phase') != item['phase']
                or (item['ordinal'] is not None and arg('--ordinal') != str(item['ordinal']))
                or archive['archive_record'] != item['archive']):
            raise ValueError('Exact actual recovery phase: ' + label)
        receipts[label] = value
    return {'policy': policy, 'policy_pin': pin(raw), 'lineage': lineage, 'lineage_raw': lineage_raw,
            'old': old, 'files': current, 'normals': normals, 'receipts': receipts,
            'dependency_root': recovery_root}


def phase_proof(value, expected, proof, files, sha, phase, ordinal):
    for key in ('root', 'receipt', 'archive'):
        same(value[key], expected[key], 'Original phase ' + key)
    same(value['normal'], proof, 'Complete original phase normal proof')
    same(value['source_manifest_sha256'], sha, 'Original phase source')
    same(value['phase'], phase, 'Original phase')
    same(value['ordinal'], ordinal, 'Original phase ordinal')
    same(value['source_after'], {'source_manifest_sha256': sha, 'files': files, 'unchanged': True},
         'Complete original phase source-after')
    if value['all_member_SHA_CRC_EOF'] is not True or value['expanded']['all_original_SHA_checked'] is not True:
        raise ValueError('Saved producer whole-original archive gates')


def collected_admission(context, binding, proof, receipt, result, after, public, *, local_root):
    p, lineage = context['policy'], context['lineage']
    root = Path(local_root)
    fixed = p['phases']['collect']
    same(proof, context['normals']['collect'], 'Same actual collect normal and complete raw-stream identities')
    same(binding['original_root'], fixed['root'], 'Actual recovery collect root')
    same({k: binding['receipt'][k] for k in ('bytes', 'sha256')},
         {k: fixed['receipt'][k] for k in ('bytes', 'sha256')}, 'Exact original collect receipt')
    same({k: binding['archive'][k] for k in ('bytes', 'sha256')}, fixed['archive'], 'Exact whole collect archive')
    same(receipt, context['receipts']['collect'], 'Unmodified source-run receipt')
    same(after, {'source_manifest_sha256': p['recovery_source_sha256'], 'files': context['files'], 'unchanged': True},
         'Actual complete recovery source-after')
    lineage_raw = read(root / 'RECOVERY_LINEAGE.original.json', 1 << 20)
    same(lineage_raw, context['lineage_raw'], 'Archived lineage equals the fixed source-owned original')
    same(receipt['archive']['members']['RECOVERY_LINEAGE.original.json'], pin(lineage_raw), 'Exact archived lineage')
    failed = [{'job_id': row['job_id'], 'ordinal': row['ordinal'], 'archive': row['archive'],
               'state': 'failed', 'exit_code': 1, 'full_original_prefix_retained': True}
              for row in lineage['prior_failed_attempts']]
    if [row['ordinal'] for row in failed] != list(range(7)):
        raise ValueError('Seven preserved prior failures')
    admission = parse(read(root / 'RECOVERY_ADMISSION.json', 1 << 20))
    expected_admission = {
        'schema': 'ndu.modal4.prospective-native-link-recovery-admission.v1', 'passed': True,
        'original_producer_source': p['original_source_sha256'], 'recovery_producer_source': p['recovery_source_sha256'],
        'native_exception': lineage['native_exception'], 'preparation_plan_identity': lineage['preparation_plan_identity'],
        'model_freeze_identity': lineage['model_freeze_identity'], 'original_selection_and_HEAD_inherited': True,
        'failed_attempts': failed, 'preflight_normal': context['normals']['preflight'],
        'original_generic_input_and_output_single_link_rule_unchanged': True,
        'actual_runtime_amendment_explicit': True, 'no_original_once_key_replay': True,
        'github_publication_before_recovery_execution_claimed': False}
    same(admission, expected_admission, 'Exact actual composed lineage admission')
    args = proof['request']['args']
    arg = lambda name: args[args.index(name) + 1]
    bound_raw = read(root / 'BINDING.original.json', 2 << 20)
    pub_raw = read(root / 'PUBLICATION.original.json', 131072)
    same(pin(bound_raw)['sha256'], arg('--binding-sha256'), 'Actual binding bytes')
    same(pin(pub_raw)['sha256'], arg('--publication-sha256'), 'Actual publication bytes')
    bound, pub = parse(bound_raw), parse(pub_raw)
    if (bound['phase'] != 'collect' or bound['ordinal'] is not None
            or bound['selection_job'] != lineage['original_selection'] or bound['head_job'] != lineage['original_head']
            or bound['checkpoint_export'] != lineage['checkpoint_export']
            or bound['model_freeze_identity'] != lineage['model_freeze_identity']
            or bound['normal_key'] != fixed['normal_key']
            or pub['commit'] != p['execution_source_reference']
            or pub['source_manifest_sha256'] != p['recovery_source_sha256']
            or pub['binding_sha256'] != pin(bound_raw)['sha256'] or pub['authorize_once'] != fixed['normal_key']
            or pub['source_publication_kind'] != 'immutable_runtime_source_package'
            or pub['github_commit_before_execution'] is not None
            or pub['prospective_plan_identity'] != lineage['preparation_plan_identity']
            or pub['prospective_encoder_lock'] != lineage['encoder_lock']):
        raise ValueError('Exact immutable runtime release; no retrospective Git or preselection rewrite')
    for label, phase in (('selection', 'select'), ('heads', 'head')):
        saved = lineage['original_selection' if label == 'selection' else 'original_head']
        phase_proof(result[label], saved, context['normals'][phase], context['old'],
                    p['original_source_sha256'], phase, None)
    if len(result['windows']) != 7 or len(bound['windows']) != 7 or len(result['checks']) != 7:
        raise ValueError('All seven original recovered windows')
    for ordinal, (value, item, check) in enumerate(zip(result['windows'], bound['windows'], result['checks'])):
        label = 'window_%02d' % ordinal
        fixed_window = p['phases'][label]
        expected = {'root': fixed_window['root'],
                    'receipt': {'path': fixed_window['root'] + '.RECEIPT.json',
                                **{k: fixed_window['receipt'][k] for k in ('bytes', 'sha256')}},
                    'archive': {'path': fixed_window['root'] + '.original.zip', **fixed_window['archive']}}
        phase_proof(value, expected, context['normals'][label], context['files'],
                    p['recovery_source_sha256'], 'window', ordinal)
        if (any(item[k] != expected[k] for k in ('root', 'receipt', 'archive'))
                or item['job_id'] != fixed_window['job_id'] or item['normal_key'] != fixed_window['normal_key']
                or item['result'] != {'path': fixed_window['root'] + '/RESULT.json', **fixed_window['result']}
                or {k: {x: v[x] for x in ('bytes', 'sha256')} for k, v in item['normal_originals'].items()}
                   != context['normals'][label]['originals']
                or check['codec_request_return_pairs'] != 8 or check['observed_payloads'] != 4
                or check['target_payloads'] != 4 or check['operator_retained_private_bytes_read'] is not True
                or check['new_model_decoder_target_source_calls'] != 0
                or type(check['all_typed_captures']) is not int or not 1 <= check['all_typed_captures'] <= 512):
            raise ValueError('Every fixed request, original result, and saved typed/payload check')
    same(public['window_producer_source_manifest_sha256'], p['recovery_source_sha256'],
         'Public outputs name the actual recovery producer, not the original selector source')
    return {'schema': 'ndu.modal4.n7.actual-window-recovery-admission.v1', 'passed': True,
            'policy': context['policy_pin'], 'lineage': pin(lineage_raw),
            'original_plan_identity': lineage['preparation_plan_identity'],
            'original_preselection_producer': p['original_source_sha256'],
            'actual_window_producer': p['recovery_source_sha256'],
            'execution_source_reference': p['execution_source_reference'],
            'pre_execution_Git_commit_claimed': False, 'successful_normal_original_sets_read': len(context['normals']),
            'prior_failed_jobs_retained': [row['job_id'] for row in failed],
            'collect_whole_archive_read_by_caller': True,
            'private_window_archive_and_typed_checks_are_saved_producer_checks': True,
            'new_select_HEAD_window_codec_calls': 0, 'private_targets_authorized_for_transport': False}
