#!/usr/bin/env python3
"""Formal isolated account entry for the one exact saved-Blob continuation."""
import argparse
import hashlib
import importlib
import json
import logging
import os
from pathlib import Path
import sys
import types

NAMES = frozenset(('account_upload_repair.py', 'blob_upload_repair.py',
    'blob_upload_transport.py', 'server_create_only.py', 'account_mode.py',
    'private_dataset.py', 'dataset_transport.py', 'kaggle_transport.py'))
ACCOUNT_SHA = '0b1b3c0650b81f33cc0ddcb0ea7f232e0e2004ee87ce49672b94b0ee138f8c70'


def release(root, expected):
    raw = (root / 'PROTOCOL.json').read_bytes()
    if len(raw) > 32 << 10 or hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError('UPLOAD_REPAIR_PROTOCOL_IDENTITY')
    p = json.loads(raw)
    if p['status'] != 'FROZEN_FOR_ONE_SAVED_BLOB_UPLOAD_CONTINUATION':
        raise ValueError('UPLOAD_REPAIR_DRAFT_NOT_EXECUTABLE')
    if (p['method'] != 'hepta.dataset.saved-blob-upload-repair.v1'
            or p['fixed_parent_slot'] != 'server_create_only_v1'
            or p['fixed_child_slot'] != 'upload_url_repair_v1'
            or p['original_account_sha256'] != ACCOUNT_SHA
            or set(p['source_files']) != NAMES):
        raise ValueError('UPLOAD_REPAIR_SOURCE_CLOSURE')
    for name, pin in p['source_files'].items():
        file = root / name
        if file.is_symlink():
            raise ValueError('SOURCE_SYMLINK')
        data = file.read_bytes()
        if {'bytes':len(data), 'sha256':hashlib.sha256(data).hexdigest()} != pin:
            raise ValueError('UPLOAD_REPAIR_SOURCE_CHANGED')
    if any(n[:-3] in sys.modules for n in NAMES if n != 'account_upload_repair.py'):
        raise ValueError('FOREIGN_PRELOADED_SOURCE')
    return p


def main():
    os.umask(0o077)
    logging.disable(logging.CRITICAL)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('account')
    parser.add_argument('--protocol-sha256', required=True)
    parser.add_argument('--http-timeout', type=int, default=45)
    sub = parser.add_subparsers(dest='command', required=True)
    for name in ('complete-once', 'observe', 'inspect'):
        sub.add_parser(name).add_argument('--request-id', required=True)
    a = parser.parse_args()
    root = Path(__file__).resolve().parent
    protocol = release(root, a.protocol_sha256)
    if a.http_timeout != protocol['http_timeout_seconds']:
        raise ValueError('FIXED_HTTP_TIMEOUT')
    sys.path.insert(0, str(root))
    names = ('account_mode', 'kaggle_transport', 'dataset_transport', 'private_dataset',
             'server_create_only', 'blob_upload_transport', 'blob_upload_repair')
    modules = {name:importlib.import_module(name) for name in names}
    for name, module in modules.items():
        if Path(module.__file__).resolve() != root / (name + '.py'):
            raise ValueError('AUTHENTICATED_IMPORT_ORIGIN')
    A, C, U, R = (modules[n] for n in ('account_mode', 'server_create_only',
                                      'blob_upload_transport', 'blob_upload_repair'))
    if (protocol['prior_protocol_sha256'] != R.R2_SOURCE
            or set(protocol['closed_terminal_pins']) != R.TERMINAL_NAMES):
        raise ValueError('PRIOR_CLOSED_PREFIX_CLOSURE')
    terminal_raws = {}
    for name, pin in protocol['closed_terminal_pins'].items():
        data = C.bounded_read(root / name, 2 << 20)
        if {'bytes':len(data), 'sha256':hashlib.sha256(data).hexdigest()} != pin:
            raise ValueError('CLOSED_TERMINAL_CHANGED')
        terminal_raws[name] = data
    original = A.load_original_account(Path.home() / A.ORIGINAL_ACCOUNT_RELATIVE, ACCOUNT_SHA)
    config = json.loads(original.CONFIG.read_text())
    entry, _ = original.invocation(a.account, 'batch', sys.argv[2:], config)
    for name in ('KAGGLE_API_TOKEN', 'KAGGLE_USERNAME', 'KAGGLE_KEY', 'KAGGLE_CONFIG_DIR'):
        os.environ.pop(name, None)
    transport = U.UploadTransport(timeout=a.http_timeout,
        credentials_file=entry['credentials_file'], expected_username=entry['username'])
    transport._load_credentials = types.MethodType(original.isolated_oauth_load, transport)
    manager = R.UploadRepair(transport, Path(entry['batch_state_dir']) / 'private_datasets_v1',
        source_sha256=a.protocol_sha256, original_pins=protocol['original_journal_pins'],
        prior_pins=protocol['prior_prefix_pins'], terminal_raws=terminal_raws,
        terminal_pins=protocol['closed_terminal_pins'])
    with manager.locked():
        if a.command == 'complete-once':
            result = manager.complete_once(a.request_id)
        elif a.command == 'observe':
            result = manager.observe(a.request_id)
        else:
            manager._load(a.request_id)
            result = manager._public()
    print(json.dumps(modules['kaggle_transport'].scrub({'ok':True, 'result':result}),
                     sort_keys=True, allow_nan=False))
    return 0 if result['status'] in ('CREATE_ACK_PENDING_READBACK',
        'PRIVATE_VERSION_1_WHOLE_INPUTS_VERIFIED') else 4


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except SystemExit:
        raise
    except Exception as exc:
        code = getattr(exc, 'code', 'UPLOAD_REPAIR_ENTRY_FAILED')
        if not isinstance(code, str) or not code.replace('_', '').isalnum():
            code = 'UPLOAD_REPAIR_ENTRY_FAILED'
        print(json.dumps({'ok':False, 'error':{'code':code, 'type':type(exc).__name__}}))
        raise SystemExit(2)
