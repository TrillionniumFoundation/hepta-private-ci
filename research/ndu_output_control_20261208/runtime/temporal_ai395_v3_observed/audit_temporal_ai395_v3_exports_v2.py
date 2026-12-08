"""Concrete original provider export audit. Pure stdlib; zero neural execution."""
import argparse
import hashlib
import json
import re
from pathlib import Path

BASE = Path('/home/qq/HeptaRuntimeTasks/ndu-temporal-logmass-ai395-v3-88bf4ebef313')
JOBS = Path('/home/qq/.local/state/hepta-runtime-mac-worker/jobs')
SOURCE = 'eafc3c261630b81cc54c3ad6c838a7f0d581c39ed9e70870fbf2feca1a928621'
PROTOCOL = 'b5e1f647b15c03f8d88de4b5a98415fbd0dc4291a9aa7221351f0761060969bd'
H_FILES = ('request.json', 'launch.json', 'exit.json', 'stdout.log', 'stderr.log')


def require(value, message):
    if not value:
        raise ValueError(message)


def encoded(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + '\n').encode()


def file_row(path, kind, allowed_h_files=()):
    path = Path(path)
    require(path == path.resolve() and
            (path.is_relative_to(BASE) or path in allowed_h_files) and
            path.is_file() and not path.is_symlink() and path.stat().st_nlink == 1,
            'Export member must be a declared original single-link regular file')
    before = path.stat()
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1048576), b''):
            digest.update(block)
    after = path.stat()
    require((before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns) ==
            (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns),
            'Original export member changed during full byte read')
    return {'path': str(path), 'bytes': after.st_size,
            'sha256': digest.hexdigest(), 'kind': kind}


def audit_provider(job, target, pending_test_finalization=False):
    """Create a new complete manifest only after actual total/count admission."""
    target = Path(target)
    require(target.is_relative_to(BASE) and not target.exists(), 'New owned manifest required')
    require(re.fullmatch(r'[0-9a-f]+-[0-9a-f]+-[0-9a-f]+', job['job_id']), 'Invalid original job id')
    jobdir = JOBS / job['job_id']
    allowed_h = tuple(jobdir / name for name in H_FILES)
    rows, seen, archives = [], set(), []

    def add(path, kind):
        path = Path(path)
        require(path != target, 'Manifest cannot recursively include itself')
        require(str(path) not in seen, 'Duplicate payload path')
        row = file_row(path, kind, allowed_h)
        rows.append(row)
        seen.add(str(path))
        return row

    labels = job['completed_logical_labels']
    require(labels and len(set(labels)) == len(labels), 'Unique completed logical tasks required')
    for label in labels:
        require(re.fullmatch(r'(train-r\d{2}-u\d{3}-\d{3}|test-m\d{2}-h[13]-b[0-3])', label),
                'Unexpected logical task label')
        task = BASE / 'tasks' / label
        outcome = json.loads((task / 'OUTCOME.json').read_bytes())
        require(outcome['status'] == 'complete_retained' and outcome['scientific_returncode'] == 0
                and outcome['scientific_success_reported'] is True
                and outcome['source_manifest_sha256'] == SOURCE
                and outcome['protocol_sha256'] == PROTOCOL
                and outcome['archive_all_bytes_independently_read'] is True
                and outcome['every_raw_member_hash_size_verified'] is True
                and outcome['exact_raw_member_set_verified'] is True,
                'Original complete science and full raw tree retention are mandatory')
        archive = add(task / 'RESULTS.tar.gz', 'complete_original_scientific_archive')
        require(archive['bytes'] == outcome['archive_bytes'] and
                archive['sha256'] == outcome['archive_sha256'], 'Original archive changed')
        archives.append(archive)
        add(task / 'OUTCOME.json', 'original_outside_archive_outcome')
        plan = add(BASE / 'plans' / (label + '.json'), 'original_execution_plan')
        require(plan['sha256'] == outcome['plan_sha256'], 'Original plan changed')
    for label in job.get('prepared_but_never_dispatched_logical_labels', []):
        add(BASE / 'plans' / (label + '.json'), 'original_plan_not_dispatched_in_this_provider_job')
    if job.get('group_directory') is not None:
        group = BASE / job['group_directory']
        require(group == group.resolve() and group.is_relative_to(BASE), 'Unsafe original group path')
        for path in sorted(group.glob('*.json')):
            if path != target:
                add(path, 'original_provider_group_receipt')

    original = {}
    for name in H_FILES:
        add(jobdir / name, 'original_h_supervisor_' + name)
        if name.endswith('.json'):
            original[name] = json.loads((jobdir / name).read_bytes())
    request, launch, terminal = (original[name] for name in H_FILES[:3])
    require(request['job_id'] == terminal['job_id'] == job['job_id'] and
            request['job_dir'] == str(jobdir) and request['launch_nonce'] == terminal['launch_nonce'],
            'Original h terminal identity/nonce is not bound to original request')
    require(request['unit'] == launch['unit'] == 'hepta-runtime-job-' + job['job_id'] and
            launch['backend'] == 'systemd', 'Original admitted resource-limited h backend differs')
    require(request['executable'] == '/usr/bin/python3' and request['env'] == {} and
            request['timeout_seconds'] == 600 and request['cpu_quota_percent'] == 100 and
            request['nice'] == 10 and request['memory_max_bytes'] == 2147483648,
            'Original provider request limits changed')
    if job.get('expected_args') is not None:
        require(request['args'] == job['expected_args'], 'Original provider argv differs')
    if job.get('expected_request_digest') is not None:
        require(request['request_digest'] == job['expected_request_digest'], 'Original request digest differs')
    expected_exit = 1 if job['terminal_classification'] == 'resource_group_stop_before_next_dispatch' else 0
    require(terminal['exit_code'] == expected_exit and terminal['cancelled'] is False and
            terminal['timed_out'] is False and terminal['output_complete'] is True and
            terminal['output_durable'] is True, 'Original h job is not completely observed and durable')
    for stream in ('stdout', 'stderr'):
        log = next(row for row in rows if row['path'] == str(jobdir / (stream + '.log')))
        require(terminal['log_synced'][stream] is True and terminal['log_errors'][stream] is None and
                terminal['log_truncated'][stream] is False and
                terminal['log_bytes'][stream]['stored'] == terminal['log_bytes'][stream]['seen'] == log['bytes'],
                'Original h output is incomplete or truncated')

    manifest = {
        'schema': 'hepta.temporal-ai395-v3.actual-provider-export-set.v2',
        'status': 'complete' if pending_test_finalization else 'complete_export_verified',
        'source_manifest_sha256': SOURCE, 'protocol_sha256': PROTOCOL,
        'provider_job_id': job['job_id'], 'provider_execution_key': job['execution_key'],
        'original_h_request_digest': request['request_digest'],
        'provider_terminal_classification': job['terminal_classification'],
        'logical_labels': labels, 'payload_files': rows,
        'all_listed_payload_bytes_read_again': True,
        'original_h_request_launch_terminal_and_complete_logs_included': True,
        'original_group_failure_reclassified_as_success': False,
        'this_manifest_path': str(target),
        'this_manifest_sha256_is_recorded_in_separate_final_index': True,
        'actual_export_file_count_including_this_manifest': len(rows) + 1,
        'actual_export_bytes_including_this_manifest': 0,
        'actual_outside_archive_metadata_bytes_including_this_manifest': 0,
        'previous_metadata_reserve_bytes': 32768 * len(archives),
        'per_provider_export_byte_limit': 134217728,
        'per_provider_export_artifact_count_limit': 32,
        'scientific_source_or_original_receipts_modified': False,
        'new_neural_requests_optimizer_updates_or_model_instantiations': 0}
    archive_bytes = sum(row['bytes'] for row in archives)
    payload_bytes = sum(row['bytes'] for row in rows)
    for _ in range(10):
        data = encoded(manifest)
        total = payload_bytes + len(data)
        metadata = total - archive_bytes
        if manifest['actual_export_bytes_including_this_manifest'] == total:
            break
        manifest['actual_export_bytes_including_this_manifest'] = total
        manifest['actual_outside_archive_metadata_bytes_including_this_manifest'] = metadata
    else:
        raise ValueError('Manifest self-byte accounting did not converge')
    require(total <= 134217728 and len(rows) + 1 <= 32, 'Actual complete export exceeds frozen envelope')
    require(metadata <= manifest['previous_metadata_reserve_bytes'], 'Actual metadata exceeds original reserve')
    with target.open('xb') as stream:
        stream.write(data)
    return {'job_id': job['job_id'], 'manifest_path': str(target),
            'manifest_sha256': hashlib.sha256(data).hexdigest(), 'manifest_bytes': len(data),
            'logical_labels': labels, 'archive_bytes': archive_bytes,
            'actual_metadata_bytes': metadata, 'metadata_reserve_bytes': 32768 * len(archives),
            'actual_export_bytes': total, 'actual_export_artifact_count': len(rows) + 1,
            'original_h_request_digest': request['request_digest'],
            'source_or_original_receipt_mutations': 0}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--job-list', required=True)
    parser.add_argument('--job-list-sha256', required=True)
    parser.add_argument('--export-audit-label', required=True)
    args = parser.parse_args()
    require(re.fullmatch(r'[A-Za-z0-9_-]+', args.export_audit_label), 'Unsafe audit label')
    spec_bytes = Path(args.job_list).read_bytes()
    require(hashlib.sha256(spec_bytes).hexdigest() == args.job_list_sha256, 'Original job-list pin differs')
    spec = json.loads(spec_bytes)
    require(spec['source_manifest_sha256'] == SOURCE and spec['protocol_sha256'] == PROTOCOL,
            'Original source/protocol cohort differs')
    root = BASE / 'exports' / args.export_audit_label
    root.mkdir(parents=True, exist_ok=False)
    summaries = [audit_provider(job, root / (job['job_id'] + '.json')) for job in spec['jobs']]
    require(summaries, 'No original completed exports to audit')
    index = {'schema': 'hepta.temporal-ai395-v3.actual-provider-export-index.v2',
             'source_manifest_sha256': SOURCE, 'protocol_sha256': PROTOCOL,
             'original_job_list_sha256': args.job_list_sha256, 'provider_jobs': summaries,
             'all_actual_export_sets_fit_128MiB_and_32_artifacts': True,
             'all_actual_metadata_fits_original_per_logical_32768_byte_reserve': True,
             'original_h_receipts_and_complete_logs_included': True,
             'index_is_a_separate_zero_science_audit_artifact': True,
             'new_neural_requests_optimizer_updates_or_model_instantiations': 0}
    data = encoded(index)
    with (root / 'INDEX.json').open('xb') as stream:
        stream.write(data)
    print(json.dumps({'status': 'all_actual_export_sets_verified', 'provider_jobs': len(summaries),
                      'logical_tasks': sum(len(row['logical_labels']) for row in summaries),
                      'maximum_actual_export_bytes': max(row['actual_export_bytes'] for row in summaries),
                      'maximum_actual_export_artifact_count': max(row['actual_export_artifact_count'] for row in summaries),
                      'maximum_actual_metadata_bytes': max(row['actual_metadata_bytes'] for row in summaries),
                      'index_path': str(root / 'INDEX.json'), 'index_bytes': len(data),
                      'index_sha256': hashlib.sha256(data).hexdigest()}, sort_keys=True), flush=True)


if __name__ == '__main__':
    main()
