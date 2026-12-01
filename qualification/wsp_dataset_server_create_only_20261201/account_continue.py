#!/usr/bin/env python3
"""Formal, isolated account entry for one fixed server-Create continuation."""
import argparse
import hashlib
import importlib
import json
import logging
import os
from pathlib import Path
import sys
import types

NAMES = frozenset(('account_continue.py', 'server_create_only.py', 'account_mode.py',
                   'private_dataset.py', 'dataset_transport.py', 'kaggle_transport.py'))
ACCOUNT_SHA = '0b1b3c0650b81f33cc0ddcb0ea7f232e0e2004ee87ce49672b94b0ee138f8c70'


def release(root, expected):
    p = root / 'PROTOCOL.json'
    with p.open('rb') as f:
        raw = f.read((32 << 10) + 1)
    if len(raw) > 32 << 10 or hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError('CONTINUATION_PROTOCOL_IDENTITY')
    protocol = json.loads(raw)
    if protocol['status'] != 'FROZEN_FOR_ONE_ORIGINAL_SERVER_CREATE_ONLY':
        raise ValueError('CONTINUATION_DRAFT_NOT_EXECUTABLE')
    if (protocol['method'] != 'hepta.dataset.server-create-only-continuation.v1'
            or protocol['fixed_slot'] != 'server_create_only_v1'
            or protocol['original_account_sha256'] != ACCOUNT_SHA
            or set(protocol['source_files']) != NAMES):
        raise ValueError('CONTINUATION_SOURCE_CLOSURE')
    for name, pin in protocol['source_files'].items():
        path = root / name
        if path.is_symlink():
            raise ValueError('SOURCE_SYMLINK')
        data = path.read_bytes()
        if {'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()} != pin:
            raise ValueError('CONTINUATION_SOURCE_CHANGED')
    if any(n[:-3] in sys.modules for n in NAMES if n != 'account_continue.py'):
        raise ValueError('FOREIGN_PRELOADED_SOURCE')
    return protocol


def main():
    os.umask(0o077)
    logging.disable(logging.CRITICAL)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('account')  # Selection is checked by the unchanged installed guard.
    parser.add_argument('--protocol-sha256', required=True)
    parser.add_argument('--http-timeout', type=int, default=45)
    sub = parser.add_subparsers(dest='command', required=True)
    for name in ('continue-once', 'observe', 'inspect'):
        sub.add_parser(name).add_argument('--request-id', required=True)
    a = parser.parse_args()
    root = Path(__file__).resolve().parent
    protocol = release(root, a.protocol_sha256)
    if a.http_timeout != protocol['http_timeout_seconds']:
        raise ValueError('FIXED_HTTP_TIMEOUT')
    sys.path.insert(0, str(root))
    modules = {name: importlib.import_module(name) for name in
               ('account_mode', 'kaggle_transport', 'dataset_transport', 'private_dataset', 'server_create_only')}
    for name, module in modules.items():
        if Path(module.__file__).resolve() != root / (name + '.py'):
            raise ValueError('AUTHENTICATED_IMPORT_ORIGIN')
    A, C = modules['account_mode'], modules['server_create_only']
    original = A.load_original_account(Path.home() / A.ORIGINAL_ACCOUNT_RELATIVE, ACCOUNT_SHA)
    config = json.loads(original.CONFIG.read_text())
    entry, _ = original.invocation(a.account, 'batch', sys.argv[2:], config)
    for name in ('KAGGLE_API_TOKEN', 'KAGGLE_USERNAME', 'KAGGLE_KEY', 'KAGGLE_CONFIG_DIR'):
        os.environ.pop(name, None)
    transport = C.ScopedTransport(timeout=a.http_timeout,
        credentials_file=entry['credentials_file'], expected_username=entry['username'])
    transport._load_credentials = types.MethodType(original.isolated_oauth_load, transport)
    manager = C.Continuation(transport, Path(entry['batch_state_dir']) / 'private_datasets_v1',
        source_sha256=a.protocol_sha256, original_pins=protocol['original_journal_pins'])
    with manager.locked():
        if a.command == 'continue-once':
            result = manager.continue_once(a.request_id)
        elif a.command == 'observe':
            result = manager.observe(a.request_id)
        else:
            manager._load(a.request_id)
            result = manager._public()
    print(json.dumps(modules['kaggle_transport'].scrub({'ok': True, 'result': result}),
                     sort_keys=True, allow_nan=False))
    return 0 if result['status'] in ('CREATE_ACK_PENDING_READBACK',
        'PRIVATE_VERSION_1_WHOLE_INPUTS_VERIFIED') else 4


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except SystemExit:
        raise
    except Exception as exc:
        code = getattr(exc, 'code', 'CONTINUATION_ENTRY_FAILED')
        if not isinstance(code, str) or not code.replace('_', '').isalnum():
            code = 'CONTINUATION_ENTRY_FAILED'
        print(json.dumps({'ok': False, 'error': {'code': code, 'type': type(exc).__name__}}))
        raise SystemExit(2)
