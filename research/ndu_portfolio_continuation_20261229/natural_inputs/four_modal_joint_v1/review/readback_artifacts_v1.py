"""Read-only original artifact/lifecycle audit; no private ZIP decompression."""
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import stat
import zipfile

CONT = Path('/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/continuation-20261229')
ACTUAL = CONT/'execution/four_functional_joint_actual_colab_v1'
OUT = CONT/'natural_inputs/four_modal_joint_actual_review_v1'
SHA = {
    'ARTIFACT_REVIEW.json': 'f8e4c3e70e9aaadf638f3bd33aabcc9673fb029d5bd439cbb76ac4d88ec398e1',
    'FINAL_EXECUTION_RECEIPT_V2.json': '06080bef98fc02d86b67331e2207edfe7185cd1b2d93c3b46243f14f8e73f2aa',
    'OWN_LEASE_RELEASE_RECEIPT_V2.json': '2d177a8be9be74eceefea2d8c10c7cd8ea0ebce7a37a61d77d8665f97da77d53',
    'LIFECYCLE_ORIGINAL_PROJECTION.json': 'cca5e343e0142f08ebf30ac8e1110990edf382681f10baa7dcfbc7ceb7a3c830',
}
PUBLIC = {
    'RUN_RECEIPT.json', 'SUPERVISOR_COMMAND.json', 'SUPERVISOR_RECEIPT.json', 'TREE_MEMORY_OBSERVATION.json',
    'logs/qualify.stderr.log', 'logs/qualify.stdout.log', 'logs/supervisor.stderr.log', 'logs/supervisor.stdout.log',
    'results/ENTRY_RECEIPT.json', 'results/NORMAL_RESULT.json', 'results/QUALIFICATION.json',
    'results/REJECTIONS.partial.jsonl', 'results/RESULTS.partial.jsonl',
    'results/SOURCE_AFTER.json', 'results/SOURCE_BEFORE.json',
    'results/crash.stderr.log', 'results/crash.stdout.log', 'results/crash/CRASH_BOUNDARY.json',
    'results/crash/CRASH_EXCEPTION_CONTEXT.json', 'results/crash/SOURCE_BEFORE.json',
    'results/resume.stderr.log', 'results/resume.stdout.log', 'results/resume/ENTRY_RECEIPT.json',
    'results/resume/REJECTIONS.partial.jsonl', 'results/resume/RESUME_RESULT.json',
    'results/resume/SOURCE_AFTER.json', 'results/resume/SOURCE_BEFORE.json',
}


def identity(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def read(path, cap=4_194_304):
    path = Path(path)
    assert not path.is_symlink() and path.is_file() and path.stat().st_size <= cap
    return path.read_bytes()


def save(name, value):
    raw = (json.dumps(value, sort_keys=True, indent=2, allow_nan=False)+'\n').encode()
    path = OUT/name
    with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), 'wb') as handle:
        handle.write(raw); handle.flush(); os.fsync(handle.fileno())
    return dict(path=str(path), **identity(raw))


def main():
    originals, identities = {}, {}
    for name, expected in SHA.items():
        raw = read(ACTUAL/name)
        assert identity(raw)['sha256'] == expected
        originals[name] = json.loads(raw); identities[name] = identity(raw)
    artifact = originals['ARTIFACT_REVIEW.json']
    final = originals['FINAL_EXECUTION_RECEIPT_V2.json']
    release = originals['OWN_LEASE_RELEASE_RECEIPT_V2.json']
    projection = originals['LIFECYCLE_ORIGINAL_PROJECTION.json']
    collect_raw = read(artifact['collect_response']['path'])
    assert identity(collect_raw) == {k: artifact['collect_response'][k] for k in ('bytes', 'sha256')}
    collect = json.loads(collect_raw)
    assert collect['ok'] is True
    result = collect['result']; receipts = result['receipts']
    assert result['state'] == projection['state'] == final['state'] == 'COLLECTED'
    assert projection['receipts'] == receipts and projection['effects'] == result['effects']
    assert projection['events'] == result['events']
    assert result['provider'] == final['provider'] == 'colab'
    assert result['account'] == final['account'] == 'tomas'
    assert result['request_id'] == final['request_id'] == release['request_id'] == 'ndu-four-functional-ca8ebade3ce1-v1'
    assert result['adapter_job_id'] == final['adapter_job_id'] == release['adapter_job_id']
    assert receipts['release'] == release['official_release']
    assert receipts['release']['phase'] == final['own_lease_release_phase'] == 'released'
    assert receipts['release']['owned_runtime'] is True and receipts['release']['owned_kernel'] is True
    assert all(receipts['release'][k] == 1 for k in ('runtime_submit_attempts', 'kernel_submit_attempts', 'release_submit_attempts'))
    assert receipts['observation']['submit_attempts'] == 1 and receipts['observation']['cloud_execution_stopped'] is True
    assert result['effects']['release']['status'] == 'confirmed'
    for field in ('endpoint', 'kernel_id'):
        assert receipts['release'][field] == receipts['run'][field] == receipts['observation'][field]
    assert receipts['run']['session_id'] == receipts['observation']['session_id'] == receipts['submit_local']['session_id']
    assert 'session_id' not in receipts['release'] and release['session_id_not_declared_by_release_schema'] is True
    assert result['input_verification']['cgroup_enforced'] is False
    receipt = json.loads(read(ACTUAL/'public_review/RUN_RECEIPT.json'))
    assert receipt['scientific_launch_count'] == 1 and receipt['scientific_passed'] is True
    assert receipt['affinity'] == [0] and receipt['inherited_per_process_rlimit_as'] == [2**31, 2**31]
    assert receipt['whole_tree_memory_enforcement']['aggregate_two_gib_limit_observed'] is False
    assert receipt['process_tree_quiescent_before_artifact_io'] is True
    assert receipt['supervision']['complete_tree_quiescent'] is True
    files = receipts['observation']['private_inputs']['files']
    assert len(files) == 15 and sum(x['bytes'] for x in files) == 1_605_515
    assert {x['name']: {k:x[k] for k in ('bytes','sha256')} for x in files} == {
        name: row['identity'] for name,row in receipt['input_before'].items()}
    expected_public = PUBLIC | {'sources/'+name for name in receipt['source_before']}
    assert len(expected_public) == 75 and len(receipt['source_before']) == 48
    raw_lease_identifiers = {receipts[stage]['key'].encode() for stage in ('allocate','bind','release')}
    if isinstance(result.get('provision_key'), str):
        raw_lease_identifiers.add(result['provision_key'].encode())
    assert all(len(value) >= 8 for value in raw_lease_identifiers)
    history = {}
    for name in ('FAILED_STATUS.json', 'FAILED_TOOL_OUTPUT.json', 'FINAL_RECEIPT_READER_V1.py', 'REVISION_REASON.txt'):
        b = read(ACTUAL/'metadata_failure_history_v1'/name, 16384)
        history[name] = identity(b)
        assert all(value not in b for value in raw_lease_identifiers)
        if name == 'FAILED_STATUS.json':
            assert json.loads(b)['exit_code'] == 1
        elif name == 'FAILED_TOOL_OUTPUT.json':
            assert "KeyError: 'session_id'" in json.loads(b)['stderr']
    checked = []
    for archive in artifact['archives']:
        raw = read(archive['path'])
        assert identity(raw) == {k:archive[k] for k in ('bytes','sha256')}
        with zipfile.ZipFile(archive['path']) as z:
            infos = z.infolist(); names = [i.filename for i in infos]
            assert len(names) == len(set(names)) and set(names) == set(archive['members'])
            for info in infos:
                p = PurePosixPath(info.filename)
                assert not p.is_absolute() and '..' not in p.parts and not info.is_dir()
                assert not stat.S_ISLNK(info.external_attr >> 16)
                assert info.file_size == archive['members'][info.filename]['bytes']
            public = archive['visibility'] == 'public'
            if public:
                assert set(names) == expected_public
                for name in names:
                    b = z.read(name)  # Public contents only; CRC is checked by zipfile.
                    assert identity(b) == archive['members'][name]
                    assert read(ACTUAL/'public_review'/name) == b
                    assert all(value not in b for value in raw_lease_identifiers)
            else:
                # Inspect central-directory names/sizes and hash original bytes.
                # Do not call read/testzip/extract on a private member.
                assert len(names) == (8 if archive['group'].endswith('_tensors') else 9)
            checked.append(dict(group=archive['group'], visibility=archive['visibility'],
                identity=identity(raw), member_count=len(names), original_bytes_exact=True,
                payloads_read=public, crc_independently_checked=public,
                operator_crc_attestation=archive['crc_passed']))
    assert len(checked) == 3 and sorted(x['member_count'] for x in checked) == [8,9,75]
    public_lifecycle = dict(schema='hepta.four-functional-joint-public-lifecycle.v1',
        request_id=result['request_id'], provider='colab', account='tomas', state='COLLECTED',
        own_lease_released=True, runtime_submit_attempts=1, kernel_submit_attempts=1,
        release_submit_attempts=1, source_sha256=receipts['observation']['code_sha256'],
        private_input_manifest_sha256=receipts['observation']['private_inputs']['manifest_sha256'],
        input_count=15, input_bytes=1605515, scientific_seconds=receipt['scientific_seconds'],
        affinity=[0], inherited_per_process_as=[2**31,2**31],
        aggregate_memory_cap_established=False, provider_cgroup_enforced=False,
        process_tree_quiescent_before_artifact_io=True,
        original_receipt_identities=identities, collect_original=identity(collect_raw),
        raw_provider_lease_fields_omitted=True, external_delivery_acknowledged=False,
        metadata_v1_key_error_preserved=True, metadata_failure_history=history, science_reexecuted=False)
    safe = save('PUBLIC_LIFECYCLE_V1.json', public_lifecycle)
    audit = dict(schema='hepta.four-functional-joint-artifact-lifecycle-audit.v1', passed=True,
        original_receipt_identities=identities, collect_original=identity(collect_raw),
        archives=checked, public_members_checked=75, original_input_identities_checked=15,
        source_members_checked=48, raw_lease_identifier_scan_passed=True,
        provider_and_own_release_verified=True, public_lifecycle=safe, metadata_failure_history=history,
        private_zip_decompressed=False, private_tensor_loaded=False,
        model_or_native_reexecution=False)
    output = save('ARTIFACT_LIFECYCLE_AUDIT_V1.json', audit)
    print(json.dumps(dict(passed=True, outputs=[safe,output])))


if __name__ == '__main__':
    main()
