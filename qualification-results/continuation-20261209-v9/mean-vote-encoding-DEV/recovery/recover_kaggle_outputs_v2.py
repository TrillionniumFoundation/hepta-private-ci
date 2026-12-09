"""Recover one completed private Kaggle output set with immutable per-file progress."""

from pathlib import Path
import fcntl
import hashlib
import json
import logging
import os
import sys
import time
import types


REQUEST = 'hc-229ed35d17f01c10446d334dbedfe48df1c9cbd2'
REF = 'fosun1/hepta-hc-229ed35d17f01c1-c8fe5013383324e30be203be'
KERNEL = 150822963
SOURCE_SHA = '587786d08787dbe71490295ad8f65a8ad247bb1ae040dbc524f435e5119b9347'
ROOT = Path('/home/qian-qi/hepta-mean-vote-output-recovery-20261209-v1')
LAUNCHER = Path('/home/qian-qi/.hepta-kaggle-adoption-releases/ordinary-account-private-inputs-nbm-20261204-create-ref-v1/account_launcher.py')
MANIFEST = 'hepta-execution-manifest.json'
MAX_BYTES = 8 * 1024 * 1024
PINS = {
    'kaggle_transport.py': '54cf44baba15112b4cc6bc9b31d83bae2cbc1b9c0f7c4df0a5507368f04914e2',
    'kaggle_jobs.py': '5d509f9dff6498aadae56527752f70aeede62388f67b5e43605ede88c5fb85ef',
    'kaggle_create_only.py': 'cf47a57c22447a2b018d9613dc4b52a6b7bfa30eb76a6a0f930a8d5a11f7d5d1',
}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def write_new(path, value):
    raw = value if isinstance(value, bytes) else (json.dumps(value, sort_keys=True, indent=2) + '\n').encode()
    with path.open('xb') as stream:
        assert stream.write(raw) == len(raw)
        stream.flush()
        os.fsync(stream.fileno())
    descriptor = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def main():
    started, cpu = time.monotonic_ns(), time.process_time_ns()
    assert sys.flags.isolated and sys.flags.dont_write_bytecode and not sys.flags.optimize
    os.umask(0o077)
    logging.disable(logging.CRITICAL)
    attempt_name = sys.argv[1]
    assert attempt_name.isascii() and attempt_name.isalnum() and len(attempt_name) <= 16
    attempt = ROOT / attempt_name
    payloads = ROOT / 'payloads'
    lock = None
    attempt_created = False
    deadline = time.monotonic() + 240
    result = {'schema': 'hepta.original-kaggle-output-recovery.v1', 'request_id': REQUEST,
              'notebook_ref': REF, 'kernel_id': KERNEL, 'notebook_version': 1,
              'source_sha256': SOURCE_SHA, 'completed': False, 'files': [], 'errors': [],
              'provider_compute_mutations': 0, 'new_fit_calls': 0, 'new_independent_samples': 0}
    try:
        ROOT.mkdir(mode=0o700, exist_ok=True)
        assert ROOT.resolve(strict=True) == ROOT
        lock = os.open(ROOT / 'recovery.lock', os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        attempt.mkdir(mode=0o700)
        attempt_created = True
        payloads.mkdir(mode=0o700, exist_ok=True)
        assert payloads.resolve(strict=True) == payloads
        write_new(attempt / 'SOURCE.py', Path(__file__).read_bytes())
        write_new(attempt / 'INTENT.json', result)
        launcher_raw = LAUNCHER.read_bytes()
        assert sha(launcher_raw) == '8eafc6f286b23cb63616d259dc62b16d6f076b70e115a007ed2148c4e022f870'
        launcher = types.ModuleType('_original_sunfo_account_launcher')
        launcher.__file__ = str(LAUNCHER)
        exec(compile(launcher_raw, str(LAUNCHER), 'exec'), launcher.__dict__)
        config = json.loads(launcher.CONFIG.read_bytes())
        entry, _ = launcher.invocation('sunfo', 'batch', ['artifacts'], config)
        assert entry['username'] == 'fosun1'
        release = launcher.RELEASES['batch']
        for name, digest in PINS.items():
            assert sha((release / name).read_bytes()) == digest
        for key in ('KAGGLE_API_TOKEN', 'KAGGLE_USERNAME', 'KAGGLE_KEY', 'KAGGLE_CONFIG_DIR'):
            os.environ.pop(key, None)
        sys.path.insert(0, str(release))
        import kaggle_transport
        import kaggle_jobs
        from kaggle_create_only import CreateOnlyKaggleAdapter
        kaggle_transport.KaggleTransport._load_credentials = launcher.isolated_oauth_load
        transport = kaggle_transport.KaggleTransport(timeout=45, credentials_file=entry['credentials_file'],
                                                     expected_username=entry['username'])
        adapter = CreateOnlyKaggleAdapter(transport, Path(entry['batch_state_dir']))
        def read_stage(name, operation):
            for retry in range(3):
                result['current_stage'] = name
                if time.monotonic() >= deadline:
                    raise TimeoutError('recovery pass deadline')
                transport.timeout = max(1, min(45, int(deadline - time.monotonic())))
                begin = time.monotonic_ns()
                event = {'stage': name, 'attempt': retry + 1}
                try:
                    returned = operation()
                    event['complete'] = True
                    return returned
                except kaggle_transport.AdapterError as error:
                    event.update(complete=False, error=error.as_dict())
                    if error.code not in ('TRANSPORT_ERROR', 'DOWNLOAD_TRANSPORT_ERROR') or retry == 2:
                        raise
                finally:
                    event['wall_ns'] = time.monotonic_ns() - begin
                    result.setdefault('read_stages', []).append(event)
                    write_new(attempt / ('read-stage-' + str(len(result['read_stages'])) + '.json'), event)
                    print(json.dumps(event, sort_keys=True), flush=True)

        with adapter.ledger.locked(REQUEST):
            record = adapter.ledger.load(REQUEST)
            assert record['notebook_ref'] == REF and record['notebook_version'] == 1
            assert record['kernel_id'] == KERNEL and record['submission_state'] == 'ACCEPTED'
            assert record['intent']['source_sha256'] == SOURCE_SHA
            account = read_stage('account_identity', lambda: adapter._account_for(record))
            read_stage('original_version_status', lambda: adapter._status(record))
            assert record['remote_state'] == 'COMPLETE'
            identity = read_stage('original_source_identity', lambda: transport.call('get', adapter.ref_params(record)))
            adapter._check_source_identity(record, identity)
            sizes, urls, warnings = read_stage('original_output_catalog', lambda: adapter._artifact_catalog(record, MANIFEST, MAX_BYTES))
            result['source_identity_response_sha256'] = kaggle_jobs.digest(identity)
            result['account_identity'] = {'username': account['username'], 'user_id': account['user_id']}
            result['catalog_warnings'] = warnings
            result['current_stage'] = 'fresh_manifest_download'
            manifest_info = transport.download(urls[MANIFEST], attempt / MANIFEST,
                                               expected_size=None, max_bytes=2 * 1024 * 1024,
                                               require_content_length=True)
            manifest_pin = kaggle_jobs.hash_file(attempt / MANIFEST)
            assert {key: manifest_info[key] for key in ('bytes', 'sha256')} == manifest_pin
            adapter._require_http_length(manifest_info, manifest_pin)
            declared = adapter._manifest_entries(attempt, REQUEST, MANIFEST)
            assert set(declared) == set(urls) - {MANIFEST}
            assert manifest_pin['bytes'] + sum(row['bytes'] for row in declared.values()) <= MAX_BYTES
            result['manifest'] = manifest_pin
            result['declared_payloads'] = len(declared)
            result['current_stage'] = 'manifest_bound_payload_downloads'
            binding = {'request_id': REQUEST, 'notebook_ref': REF, 'kernel_id': KERNEL, 'notebook_version': 1,
                       'source_sha256': SOURCE_SHA, 'manifest': manifest_pin}
            binding_path = ROOT / 'BINDING.json'
            if binding_path.exists():
                assert json.loads(binding_path.read_bytes()) == binding
            else:
                write_new(binding_path, binding)
            if (payloads / MANIFEST).exists():
                assert kaggle_jobs.hash_file(payloads / MANIFEST) == manifest_pin
            else:
                write_new(payloads / MANIFEST, (attempt / MANIFEST).read_bytes())
            preferred = ['hepta-mean-vote-mechanism-status.json', 'hepta-mean-vote-mechanism.zip']
            ordered = preferred + sorted(set(declared) - set(preferred))
            assert len(ordered) == len(set(ordered)) == len(declared)
            for number, name in enumerate(ordered):
                if time.monotonic() >= deadline:
                    result['errors'].append({'code': 'RECOVERY_PASS_DEADLINE'})
                    break
                name = kaggle_jobs.safe_name(name)
                target = payloads / name
                target.parent.mkdir(parents=True, mode=0o700, exist_ok=True)
                assert target.parent.resolve(strict=True) == target.parent
                if target.exists():
                    assert not target.is_symlink() and kaggle_jobs.hash_file(target) == declared[name]
                    result['files'].append({'path': name, **declared[name], 'retrieval': 'previous_verified_http'})
                    continue
                temporary = attempt / ('payload-' + str(number))
                before = time.monotonic_ns()
                transport.timeout = max(1, min(45, int(deadline - time.monotonic())))
                try:
                    downloaded = transport.download(urls[name], temporary, expected_size=declared[name]['bytes'],
                                                    max_bytes=declared[name]['bytes'], require_content_length=True)
                    actual = kaggle_jobs.hash_file(temporary)
                    assert actual == declared[name]
                    assert {key: downloaded[key] for key in ('bytes', 'sha256')} == actual
                    adapter._require_http_length(downloaded, actual)
                    receipt = {'path': name, **actual, 'retrieval': 'fresh_http_payload',
                               'http': downloaded, 'wall_ns': time.monotonic_ns() - before,
                               'provider_list_size': sizes[name]}
                    write_new(attempt / ('receipt-' + str(number) + '.json'), receipt)
                    os.link(temporary, target, follow_symlinks=False)
                    temporary.unlink()
                    descriptor = os.open(target.parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
                    try:
                        os.fsync(descriptor)
                    finally:
                        os.close(descriptor)
                    result['files'].append(receipt)
                    print(json.dumps({'verified_files': len(result['files']), 'declared_files': len(declared),
                                      'path': name, 'bytes': actual['bytes']}, sort_keys=True), flush=True)
                except kaggle_transport.AdapterError as error:
                    result['errors'].append({'path': name, 'error': error.as_dict(),
                                             'wall_ns': time.monotonic_ns() - before})
            result['completed'] = len(result['files']) == len(declared)
    except BaseException as error:
        result['failure'] = {'type': type(error).__name__, 'code': getattr(error, 'code', 'RECOVERY_VALIDATION_FAILED')}
        if hasattr(error, 'as_dict'):
            result['failure']['adapter_error'] = error.as_dict()
    finally:
        result['wall_ns'] = time.monotonic_ns() - started
        result['parent_cpu_ns'] = time.process_time_ns() - cpu
        result['clock_start_boundary'] = 'first statement of main before setup and validation'
        result['clock_end_boundary'] = 'before final result serialization and lock cleanup'
        try:
            if attempt_created:
                write_new(attempt / 'RESULT.json', result)
        except BaseException as error:
            result['result_capture_error'] = {'type': type(error).__name__}
            result['completed'] = False
            print(json.dumps(result, sort_keys=True), file=sys.stderr, flush=True)
        finally:
            if lock is not None:
                try:
                    fcntl.flock(lock, fcntl.LOCK_UN)
                finally:
                    os.close(lock)
    print(json.dumps(result, sort_keys=True), flush=True)
    return 0 if result['completed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
