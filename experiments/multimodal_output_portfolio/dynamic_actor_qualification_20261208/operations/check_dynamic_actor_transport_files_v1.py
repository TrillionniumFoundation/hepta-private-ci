"""Focused synthetic file-only checks for the new sixteen-part transport.

Imports the exact prepared producer without calling its main. Exercises its
actual archive partitioner and the actual retainer against a complete failed
prefix, an additional provider output, and one corrupted returned part.
No provider, download, Torch, RNG, model or optimizer operation occurs.
"""
import argparse
import copy
import hashlib
import json
from pathlib import Path
import shutil
import sys
import tarfile
from types import SimpleNamespace

import dynamic_actor_retention_common_v1 as c
import retain_dynamic_actor_kaggle_v1 as retainer

HERE = Path(__file__).resolve().parent


def put(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('x') as stream:
        json.dump(value, stream, sort_keys=True, indent=2, allow_nan=False)
        stream.write('\n')


def failure_fixture(root, t, producer, source, config):
    root.mkdir()
    raw = root / 'raw'; raw.mkdir()
    cache = root / 'cache'; artifacts = cache / 'artifacts'
    artifacts.mkdir(parents=True); (cache / 'logs').mkdir()
    claim = {'schema': 'hepta.dynamic-actor.kaggle-original-intent.v1', **config,
             'private_predecessor_mount_used': False, 'synthetic_fixture': True}
    put(raw / 'TRANSPORT_CLAIM.json', claim)
    put(artifacts / 'PROVIDER_INTENT.json', claim)
    put(raw / 'SYNTHETIC_FILE_ONLY_FIXTURE.json', {'synthetic': True, 'provider_calls': 0,
        'neural_calls': 0, 'purpose': 'failed input prefix retention, not an actual provider or scientific result'})
    put(raw / 'RESOURCE_ADMISSION.json', {'minimum_free_disk_bytes': 8 * 2**30,
        'task_storage_budget_bytes': 2 * 2**30,
        'free_disk_bytes': {'raw_filesystem': 9 * 2**30, 'working_filesystem': 9 * 2**30},
        'synthetic_resource_values_not_host_observations': True})
    (raw / 'failed_inputs').mkdir()
    (raw / 'failed_inputs/study.download-partial').write_bytes(bytes(range(256)) * 16 + b'!')
    (raw / 'ENVELOPE_FAILURE.txt').write_text('SYNTHETIC TimeoutError before any scientific process.\n')
    (artifacts / 'PROVIDER_AUXILIARY.txt').write_text('SYNTHETIC extra output: retain and charge every byte.\n')
    result = {'schema': 'hepta.dynamic-actor.kaggle-original-envelope.v1',
        'execution_key': config['execution_key'], 'logical_label': config['logical_label'],
        'protocol_sha256': c.PROTOCOL, 'source_manifest_sha256': c.SOURCE,
        'study_archive_sha256': c.STUDY, 'environment_sha256': c.ENVIRONMENT,
        'provider_wall_limit_seconds': 600, 'scientific_process_limit_seconds': 480,
        'scientific_process_started': False, 'scientific_returncode': None,
        'scientific_timeout': False, 'scientific_exit_succeeded': False,
        'original_task_sha256': None, 'envelope_exception_type': 'TimeoutError',
        'envelope_exception': 'SYNTHETIC absolute input deadline', 'synthetic_fixture': True}
    put(raw / 'ENVELOPE.json', result)
    rows = producer.inventory(raw)
    put(raw / 'COMPLETE_TREE.json', {'schema': 'hepta.complete-tree-index.v1',
        'index_excludes_only_itself': True, 'files': rows, 'failure_prefix_files_filtered': False})
    archive = root / 'ORIGINAL_SYNTHETIC.tar.gz'
    with tarfile.open(archive, 'x:gz') as stream:
        for row in rows + [{'path': 'COMPLETE_TREE.json'}]:
            stream.add(raw / row['path'], arcname=row['path'], recursive=False)
    manifest = {'schema': 'hepta.dynamic-actor.complete-archive-parts.v1',
        'execution_key': config['execution_key'], 'logical_label': config['logical_label'],
        'protocol_sha256': c.PROTOCOL, 'source_manifest_sha256': c.SOURCE,
        'complete_tree_sha256': c.sha(raw / 'COMPLETE_TREE.json'), 'raw_regular_files': len(rows) + 1,
        'raw_bytes_excluding_index': sum(row['bytes'] for row in rows),
        'all_original_success_or_failure_prefix_bytes_archived': True,
        'scientific_exit_succeeded': False, 'original_task_sha256': None, 'synthetic_fixture': True}
    producer.export_archive(archive, artifacts, manifest)
    put(artifacts / 'ARCHIVE_MANIFEST.json', manifest)
    known = sum(row['bytes'] for row in producer.inventory(raw)) + archive.stat().st_size
    known += sum(row['bytes'] for row in producer.inventory(artifacts))
    result.update(archive_manifest_sha256=c.sha(artifacts / 'ARCHIVE_MANIFEST.json'),
        archive_sha256=manifest['archive_sha256'], archive_bytes=manifest['archive_bytes'],
        local_archive_within_reserved_envelope=True,
        raw_plus_archive_plus_export_storage_bytes_before_result=known,
        task_storage_budget_bytes=c.STORAGE_BYTES, storage_within_budget_before_final_metadata=True,
        outer_wall_seconds_before_result=481.0)
    put(artifacts / 'PAIRED_RESULT.json', result)
    request_id = 'hc-synthetic-dynamic-file-only-no-provider-call'
    put(artifacts / 'hepta-execution-manifest.json', {'schema': 'hepta-artifact-manifest-v1',
        'request_id': request_id, 'files': producer.inventory(artifacts), 'synthetic_fixture': True})
    stdout = b'SYNTHETIC: zero provider calls, zero model construction.\n'
    (cache / 'logs/stdout.log').write_bytes(stdout)
    log_sha = hashlib.sha256(stdout).hexdigest()
    packet = copy.deepcopy(t.read_json(HERE / 'paired_kaggle_operations_v1/part-0/ROUTER_COLLECT.json')['result'])
    packet.update(request_id=config['execution_key'], provider_request_id=request_id,
                  state='COLLECTED', synthetic_file_fixture=True)
    packet['intent'] = {'accelerator': 'cpu', 'artifacts': sorted(c.DECLARED), 'kaggle_private': True,
        'kaggle_internet': True, 'requested_account': 'qiqian', 'requested_provider': 'kaggle',
        'source_sha256': c.sha(source), 'timeout': 600}
    packet['execution_source'] = {'original_sha256': c.sha(source),
                                'sha256': hashlib.sha256(b'SYNTHETIC_NOT_EXECUTED').hexdigest()}
    observation = {**packet['receipts']['observation'], 'request_id': request_id, 'kernel_id': 900000002,
        'notebook_ref': 'alexqipku/synthetic-dynamic-not-submitted', 'notebook_version': 1,
        'remote_state': 'COMPLETE', 'submission_state': 'ACCEPTED', 'remote_submission_state': 'ACKNOWLEDGED',
        'remote_effect_unknown': False, 'identity_verified': True}
    packet['receipts']['observation'] = observation
    packet['outcome'] = {'provider_terminal_state': 'COMPLETE', 'compute_succeeded': True, 'synthetic_fixture': True}
    packet['outputs'] = {'directory': str(cache.resolve()),
        'files': [{'name': row['path'], 'path': str((artifacts / row['path']).resolve()),
                   'bytes': row['bytes'], 'sha256': row['sha256']} for row in producer.inventory(artifacts)],
        'logs': {'stdout': {'path': str((cache / 'logs/stdout.log').resolve()), 'complete': True,
            'redacted': False, 'bytes': len(stdout), 'sha256': log_sha, 'provider_snapshot_sha256': log_sha}},
        'missing_expected_artifacts': []}
    put(cache / 'logs/provider-log-pages.json', [{'request_id': request_id,
        'notebook_ref': observation['notebook_ref'], 'notebook_version': 1, 'text': stdout.decode(),
        'cursor': '0:0', 'next_cursor': f'0:{len(stdout)}', 'snapshot_bytes': len(stdout),
        'snapshot_sha256': log_sha, 'redacted': False, 'eof': True}])
    put(cache / 'router-receipt.json', packet)
    for name, state in (('PLAN.json', 'PLANNED'), ('ACK.json', 'SUBMITTED'), ('COLLECT.json', 'COLLECTED')):
        value = copy.deepcopy(packet); value['state'] = state
        put(root / name, {'ok': True, 'result': value, 'synthetic_file_fixture': True})
    arguments = SimpleNamespace(destination=str(root / 'retained'), original_plan=str(root / 'PLAN.json'),
        original_ack=str(root / 'ACK.json'), original_collect=str(root / 'COLLECT.json'),
        submitted_source=str(source), download_root=None,
        transport_primitives=str(HERE / 'dynamic_actor_transport_primitives_v1.py'))
    report = retainer.retain(arguments)
    c.require(report['complete_retention_verified'] and report['scientific_files_qualified'] is False
        and report['overall_execution_qualification'] is False and report['recorded_resource_gates_verified'] is True,
        'A retained pre-neural failure was confused with scientific qualification')
    c.require(c.complete_inventory(raw, t) == c.complete_inventory(root / 'retained/raw', t),
              'Failed prefix lost or changed original bytes')
    c.require(report['extra_provider_artifacts_preserved'] == ['PROVIDER_AUXILIARY.txt']
        and report['actual_provider_export_files'] == 22 and report['actual_controller_metadata_files'] == 2,
        'An additional provider output, log or router metadata was omitted')
    checks = [{'case': 'complete_synthetic_failed_prefix_with_provider_extra', 'synthetic_fixture': True,
        'complete_retention_verified': True, 'scientific_files_qualified': False,
        'full_archive_sha256': report['archive_sha256'], 'raw_files': report['raw_regular_files'],
        'provider_export_files': report['actual_provider_export_files'],
        'controller_metadata_files': report['actual_controller_metadata_files'],
        'retention_receipt_sha256': c.sha(root / 'retained/VERIFIED.json')}]
    bad_cache = root / 'corrupted_returned_copy'; shutil.copytree(cache, bad_cache)
    part = bad_cache / 'artifacts/PAIRED.part00'; content = part.read_bytes()
    part.write_bytes(bytes([content[0] ^ 1]) + content[1:])
    arguments.destination = str(root / 'rejected_bad_part')
    arguments.download_root = str(bad_cache)
    try:
        retainer.retain(arguments)
    except ValueError as error:
        c.require('Original delivered bytes differ' in str(error), 'Unexpected corruption rejection')
    else:
        raise AssertionError('A corrupted returned part was admitted')
    failure = t.read_json(root / 'rejected_bad_part/RETENTION_FAILED.json')
    c.require(not (root / 'rejected_bad_part/VERIFIED.json').exists()
        and failure['complete_retention_verified'] is False and failure['overall_execution_qualification'] is False,
        'A partial copy after failed hash verification became consumable')
    c.require(c.sha(cache / 'artifacts/PAIRED.part00') == manifest['parts'][0]['sha256'],
              'The original synthetic fixture was modified')
    checks.append({'case': 'corrupted_returned_part_rejected_and_failure_preserved', 'synthetic_fixture': True,
        'complete_retention_verified': False, 'failure_receipt_sha256': c.sha(root / 'rejected_bad_part/RETENTION_FAILED.json')})
    return checks


def main():
    parser = argparse.ArgumentParser(description=__doc__); parser.add_argument('--output', required=True)
    args = parser.parse_args(); output = Path(args.output).resolve(); output.mkdir(parents=True, exist_ok=False)
    t = c.load_module(HERE / 'dynamic_actor_transport_primitives_v1.py', c.TRANSPORT, 'fixture_transport16')
    operations = t.read_json(HERE / 'dynamic_actor_operations_v1/OPERATIONS.json')
    checks = []
    for row in operations['tasks']:
        source = HERE / 'dynamic_actor_operations_v1' / row['relative_directory'] / 'source.py'
        config = c.source_configuration(source)
        c.require(config['archive_part_count'] == 16 and c.sha(source) == row['source_sha256'], 'Different prepared source')
        checks.append({'case': 'prepared_original_CONFIG', 'execution_key': config['execution_key'],
                       'source_sha256': c.sha(source), 'source_main_not_executed': True})
    source = HERE / 'dynamic_actor_operations_v1/task-00/source.py'
    producer = c.load_module(source, operations['tasks'][0]['source_sha256'], 'file_only_actual_producer')
    study = HERE.parent / 'dynamic_actor_qualification_candidate/dynamic_actor_qualification_v1_bundle'
    registration = producer.verify_registration(study)
    c.require(registration['all_nine_sources_and_all_original_inputs_verified'], 'Sealed input/source gate failed')
    checks.append({'case': 'actual_preparation_source_registration', 'receipt': registration,
                   'producer_main_called': False})
    checks.extend(failure_fixture(output / 'failure_fixture', t, producer, source, c.source_configuration(source)))
    c.require('torch' not in sys.modules, 'File-only checks imported Torch')
    put(output / 'RESULT.json', {'status': 'passed', 'checks': checks,
        'common_source_sha256': c.sha(c.__file__), 'retainer_source_sha256': c.sha(retainer.__file__),
        'transport_source_sha256': c.TRANSPORT, 'producer_template_sha256': c.TEMPLATE,
        'test_source_sha256': c.sha(__file__), 'new_provider_calls': 0, 'new_Torch_imports': 0,
        'new_neural_calls': 0, 'new_optimizer_updates': 0, 'actual_dynamic_scientific_qualification_claimed': False})
    print(json.dumps({'status': 'passed', 'checks': len(checks), 'result_sha256': c.sha(output / 'RESULT.json')}, sort_keys=True))


if __name__ == '__main__':
    main()
