"""Authenticate one retained Create ACK, then exec the unchanged read-only observer."""
import hashlib
import json
import os
from pathlib import Path
import stat
import sys
import time


def pin(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def require(value, message):
    if not value:
        raise ValueError(message)


def checked(item):
    path = Path(item['path'])
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
    try:
        before = os.fstat(fd)
        require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
                and before.st_uid == os.getuid(), 'READBACK_INPUT_DESCRIPTOR')
        with os.fdopen(fd, 'rb', closefd=False) as f:
            raw = f.read((1 << 20) + 1)
        after = os.fstat(fd)
        require(len(raw) <= 1 << 20 and pin(raw) == item['pin']
                and all(getattr(before, k) == getattr(after, k) for k in
                ('st_dev', 'st_ino', 'st_size', 'st_mtime_ns', 'st_ctime_ns')),
                'READBACK_INPUT_PIN')
        return raw
    finally:
        os.close(fd)


def sync(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def write(path, raw):
    with Path(path).open('xb') as f:
        require(f.write(raw) == len(raw), 'READBACK_SHORT_WRITE')
        f.flush(); os.fsync(f.fileno())
    sync(Path(path).parent)


def main():
    started = time.monotonic(); os.umask(0o077)
    with Path(sys.argv[1]).open('rb') as f:
        raw = f.read(65537)
    require(len(raw) <= 65536 and hashlib.sha256(raw).hexdigest() == sys.argv[2],
            'READBACK_ADMISSION_PIN')
    a = json.loads(raw)
    require(a['schema'] == 'hepta-saved-create-readonly-admission-v1'
            and a['status'] == 'FROZEN_FOR_ONE_ORIGINAL_READBACK', 'READBACK_UNFROZEN')
    require(pin(Path(__file__).read_bytes()) == a['source'], 'READBACK_SOURCE')
    originals = {name: checked(item) for name, item in a['originals'].items()}
    state = json.loads(originals['STATE.json'])
    original_request = json.loads(originals['REQUEST.json'])
    owner = json.loads(originals['OBSERVER_RESULT.json'])
    native = json.loads(originals['NATIVE_STATUS.json'])
    require(state['status'] == 'UNKNOWN_NO_WRITE_REPLAY' and state['create_attempted'] is True
            and len(state['events']) == 25 and state['events'][-1]['error']['code'] == 'CREATE_ACK',
            'READBACK_ORIGINAL_STOP')
    require(owner['reaped'] is True and owner['child_exit_code'] == 4
            and owner['error'] is None and owner['within_budget'] is True
            and owner['entry_result']['result']['events'] == state['events'], 'READBACK_OWNER')
    require(native['state'] == 'failed' and native['exit_code'] == 4
            and native['output_complete'] is True and native['output_durable'] is True
            and native['terminal_publication_confirmed'] is True, 'READBACK_NATIVE_TERMINAL')
    for stream in ('stdout', 'stderr'):
        require(native['log_synced'][stream] is True and native['log_truncated'][stream] is False
                and native['log_errors'][stream] is None
                and native['log_bytes'][stream]['seen'] == native['log_bytes'][stream]['stored'],
                'READBACK_NATIVE_STREAMS')
    ref = state['ref']; account = original_request['account']['username']
    require(ref == account + '/' + state['slug'], 'READBACK_ORIGINAL_REF')
    ack = json.loads(originals['CREATE.response.json'])
    require(ack == dict(ref='/datasets/' + ref,
            url='https://www.kaggle.com/datasets/' + ref, status='Ok'), 'READBACK_EXACT_CREATE_ACK')
    create = json.loads(originals['CREATE.request.json'])
    require(create['owner_slug'] == account and create['slug'] == state['slug']
            and create['is_private'] is True and 'dataset_id' not in create
            and 'id' not in create, 'READBACK_CREATE_TARGET')
    files = original_request['manifest']['files']; tokens = []
    require(len(files) == 6, 'READBACK_SIX_ORIGINAL_FILES')
    for i, file in enumerate(files):
        label = 'BLOB_%02d' % i
        blob = json.loads(originals[label + '.response.json'])
        put = json.loads(originals[label + '.put.json'])
        put_request = json.loads(originals[label + '.put_request.json'])
        require(set(blob) == {'token', 'createUrl'} and isinstance(blob['token'], str),
                'READBACK_ORIGINAL_BLOB_ACK')
        require(put['http_status'] in (200, 201) and put['response_complete'] is True
                and put['api_authorization_sent'] is False and put['redirects'] == 0
                and put['automatic_retries'] == 0 and put['body_bytes_read'] == file['bytes']
                and put['bytes_sent_expected'] == file['bytes'] and put['body_sha256'] == file['sha256']
                and put['original_blob_response_sha256'] == pin(originals[label + '.response.json'])['sha256']
                and put['response_sha256'] == pin(originals[label + '.put_response.bin'])['sha256'],
                'READBACK_COMPLETE_PUT')
        require(put_request['session_uri'] == blob['createUrl']
                and put_request['whole_file'] == {k:file[k] for k in ('bytes', 'sha256')},
                'READBACK_PUT_CAPABILITY_BINDING')
        tokens.append({'token':blob['token']})
    require(create['files'] == tokens, 'READBACK_CREATE_SAME_SIX_TOKENS')
    for item in a['old_sources'].values():
        checked(item)
    observed_request_raw = checked(a['observe_request'])
    observed_request = json.loads(observed_request_raw)
    old_outer = json.loads(originals['OUTER_REQUEST.json'])
    require(observed_request['operation'] == 'observe'
            and observed_request['request_id'] == original_request['request_id']
            and all(observed_request[k] == old_outer[k] for k in
                ('account', 'source_root', 'protocol', 'interpreter', 'python_elf', 'observer')),
            'READBACK_UNCHANGED_ACCOUNT_SOURCE')
    require(sys.executable == observed_request['interpreter'], 'READBACK_INTERPRETER')
    root = Path(a['output']); root.mkdir(mode=0o700, exist_ok=False); sync(root.parent)
    (root / 'original_prefix').mkdir(mode=0o700); sync(root)
    write(root / 'ADMISSION.private.json', raw)
    for name, content in originals.items():
        require(Path(name).name == name, 'READBACK_FLAT_ORIGINAL_NAME')
        write(root / 'original_prefix' / name, content)
    report = dict(schema='hepta-saved-create-readonly-precheck-v1', status='ADMITTED_FOR_READBACK',
        original_stop_preserved=True, exact_original_target_ack=True, complete_puts=6,
        create_same_six_tokens=True, provider_calls=0, source= a['source'],
        admission=pin(raw), original_pins={n:pin(b) for n,b in originals.items()},
        self_cpu_before_exec=time.process_time(), wall_before_exec=time.monotonic()-started,
        scope='Precheck is not Dataset identity/private/version/file verification. Same PID exec reuses unchanged observe; no write RPC path is selected. Native hard wall includes this precheck.')
    write(root / 'RESULT.json', (json.dumps(report, sort_keys=True, indent=2) + '\n').encode())
    program = Path(observed_request['source_root']) / 'observe_once.py'
    os.execve(sys.executable, [sys.executable, '-B', str(program),
        a['observe_request']['path'], pin(observed_request_raw)['sha256']], dict(os.environ))


if __name__ == '__main__':
    main()
