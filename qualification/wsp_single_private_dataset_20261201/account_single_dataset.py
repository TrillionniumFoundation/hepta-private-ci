#!/usr/bin/env python3
"""One frozen new single-file Dataset; no legacy-repair invocation."""
import argparse
import hashlib
import importlib
import json
import logging
import os
from pathlib import Path
import sys
import time
import types

NAMES = frozenset(('account_single_dataset.py', 'single_dataset.py',
                  'inherited/account_mode.py', 'inherited/private_dataset.py',
                  'inherited/dataset_transport.py', 'inherited/server_create_only.py',
                  'inherited/blob_upload_transport.py', 'inherited/download_redirect.py',
                  'inherited/kaggle_transport.py'))


def release(root, expected):
    raw = (root / 'PROTOCOL.json').read_bytes()
    if len(raw) > 32768 or hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError('PROTOCOL_IDENTITY')
    p = json.loads(raw)
    if p.get('status') != 'FROZEN_FOR_ONE_SINGLE_FILE_PRIVATE_DATASET_CREATE' or set(p['source_files']) != NAMES:
        raise ValueError('SOURCE_CLOSURE')
    for name, pin in p['source_files'].items():
        f = root / name
        if f.is_symlink() or f.resolve(strict=True) != f:
            raise ValueError('SOURCE_SYMLINK')
        data = f.read_bytes()
        if {'bytes':len(data), 'sha256':hashlib.sha256(data).hexdigest()} != pin:
            raise ValueError('SOURCE_CHANGED')
    return p


def main():
    os.umask(0o077)
    logging.disable(logging.CRITICAL)
    started, cpu = time.monotonic(), time.process_time()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('account', choices=('qiqian', 'tomas', 'sunfo'))
    parser.add_argument('--protocol-sha256', required=True)
    parser.add_argument('--http-timeout', type=int, default=45)
    sub = parser.add_subparsers(dest='command', required=True)
    create = sub.add_parser('create-once')
    create.add_argument('--request-id', required=True)
    create.add_argument('--manifest', type=Path, required=True)
    for name in ('observe', 'inspect'):
        sub.add_parser(name).add_argument('--request-id', required=True)
    a = parser.parse_args()
    root = Path(__file__).resolve().parent
    p = release(root, a.protocol_sha256)
    if (a.http_timeout != 45 or p['method'] != 'hepta.dataset.single-frozen-file-create.v1'
            or a.account != p['account_alias']):
        raise ValueError('PROTOCOL_SCOPE')
    sys.path[:0] = [str(root), str(root / 'inherited')]
    names = ('account_mode', 'kaggle_transport', 'private_dataset', 'dataset_transport',
             'server_create_only', 'blob_upload_transport', 'download_redirect', 'single_dataset')
    if any(n in sys.modules for n in names):
        raise ValueError('FOREIGN_PRELOADED_SOURCE')
    modules = {n:importlib.import_module(n) for n in names}
    for name, mod in modules.items():
        expected = root / (name + '.py') if name == 'single_dataset' else root / 'inherited' / (name + '.py')
        if Path(mod.__file__).resolve() != expected:
            raise ValueError('AUTHENTICATED_IMPORT_ORIGIN')
    A, S, K = (modules[n] for n in ('account_mode', 'single_dataset', 'kaggle_transport'))
    if p['original_account_sha256'] != A.ORIGINAL_ACCOUNT_SHA:
        raise ValueError('ORIGINAL_ACCOUNT_PIN')
    original = A.load_original_account(Path.home() / A.ORIGINAL_ACCOUNT_RELATIVE)
    config = json.loads(original.CONFIG.read_text())
    entry, _ = original.invocation(a.account, 'batch', sys.argv[2:], config)
    if entry['username'] != p['expected_username']:
        raise ValueError('PROTOCOL_ACCOUNT_IDENTITY')
    for name in ('KAGGLE_API_TOKEN', 'KAGGLE_USERNAME', 'KAGGLE_KEY', 'KAGGLE_CONFIG_DIR'):
        os.environ.pop(name, None)
    cls = S.SingleUploadTransport if a.command == 'create-once' else S.SingleReadTransport
    transport = cls(timeout=45, credentials_file=entry['credentials_file'], expected_username=entry['username'])
    transport._load_credentials = types.MethodType(original.isolated_oauth_load, transport)
    state = Path(entry['batch_state_dir']) / 'private_single_file_datasets_v1'
    manager = S.SingleDatasetManager(transport, state, source_sha256=a.protocol_sha256, protocol=p)
    with manager.locked():
        if a.command == 'create-once':
            raw = modules['server_create_only'].bounded_read(a.manifest, 1 << 20)
            result = manager.create(a.request_id, raw)
        elif a.command == 'observe':
            result = manager.observe(a.request_id)
        else:
            manager._load(a.request_id)
            result = manager._public()
    out = dict(ok=True, result=result, cost=dict(wall_seconds=time.monotonic()-started,
             cpu_seconds=time.process_time()-cpu, billing_amount=None))
    print(json.dumps(K.scrub(out), sort_keys=True, allow_nan=False))
    return 0 if result['status'] in ('CREATE_ACK_PENDING_READBACK', 'PRIVATE_VERSION_1_WHOLE_INPUTS_VERIFIED') else 4


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except SystemExit:
        raise
    except Exception as exc:
        code = getattr(exc, 'code', 'SINGLE_DATASET_ENTRY_FAILED')
        if not isinstance(code, str) or not code.replace('_', '').isalnum():
            code = 'SINGLE_DATASET_ENTRY_FAILED'
        print(json.dumps({'ok':False, 'error':{'code':code, 'type':type(exc).__name__}}))
        raise SystemExit(2)
