"""Explicit root admission for two new namespaces; no global-first-run claim."""
from pathlib import Path
from hashlib import sha256
import sw_contract as R
from sw_sources import canonical


def input_identity(binding):
    return sha256(canonical({k: v for k, v in binding.items() if k != 'root_review'})).hexdigest()


def admit(binding, stage, source_sha, output, *, retain):
    from eg_sources import descriptor, parse
    import gc_contract as C
    fields = {'schema', 'profile', 'stage', 'source_manifest_sha256', 'key', 'resources',
        'output_root', 'provider_root', 'baseline', 'root_review', 'stage_input'}
    if (type(binding) is not dict or set(binding) != fields
            or binding['schema'] != 'ndu.shared-W.step-binding.v1' or binding['profile'] != R.PROFILE
            or binding['stage'] != stage or binding['source_manifest_sha256'] != source_sha
            or binding['key'] != R.KEY + '-' + stage or binding['resources'] != R.resources(stage)
            or binding['output_root'] != str(output)):
        raise ValueError('This new source, fixed stage, namespace, outputs and resource limits')
    raw = descriptor(binding['root_review']); review = parse(raw)
    C.keep(retain, 'sw.root_review.original', {'source': binding['root_review'], 'raw': raw})
    required = ('source_review_passed', 'actual_normal_request_and_resources_admitted',
        'both_old_F_normals_full_archives_and_caches_admitted',
        'same_point_normal_full_archive_and_selected_scalar_graph_admitted',
        'same_key_attempts_reconciled', 'full_prior_exposure_disclosed')
    required += (('all_ten_R_normals_full_archives_and_same_point_seeds_admitted',
                  'actual_prepared_environment_reuse_authorized') if stage == 'project' else
                 ('new_cached_projection_normal_full_archive_tickets_and_W_admitted',
                  'actual_native_compatibility_and_current_NDU_environment_admitted',
                  'old_three_exports_after_new72seal_authorized'))
    if (review.get('schema') != 'ndu.shared-W.step-root-review.v1'
            or review.get('source_manifest_sha256') != source_sha or review.get('stage') != stage
            or review.get('input_identity') != input_identity(binding)
            or any(review.get(k) is not True for k in required)
            or review.get('global_first_run_assertion') is not None
            or review.get('new_targets_authorized') is not False
            or type(review.get('actual_origin_records')) is not list
            or not 1 <= len(review['actual_origin_records']) <= 96
            or sum(x['bytes'] for x in review['actual_origin_records']) > 64 << 20):
        raise ValueError('Actual root origin review, not templates or borrowed profile PASS')
    for record in review['actual_origin_records']:
        body = descriptor(record, R.META_CAP)
        C.keep(retain, 'sw.root_review.origin_original', {'source': record, 'raw': body})
    spec = binding['stage_input']
    expected = {'replays', 'preparation'} if stage == 'project' else {
        'project_result', 'trial_W', 'tickets', 'observed', 'checkpoint', 'target_exports',
        'native_binding', 'native_binary', 'native_compatibility', 'current_environment'}
    if type(spec) is not dict or set(spec) != expected:
        raise ValueError('Exact declared stage input surface')
    return {'input_identity': input_identity(binding), 'root_review': binding['root_review'],
        'old_source_packages_not_modified': True, 'actual_normal_execution_performed_here': False}
