#!/usr/bin/env python3
"""Original isolated account authority, restricted to a separate read-only sidecar."""
import argparse
import hashlib
import importlib
import json
import logging
import os
from pathlib import Path
import sys
import types

ACCOUNT_SHA = '0b1b3c0650b81f33cc0ddcb0ea7f232e0e2004ee87ce49672b94b0ee138f8c70'
ORIGINAL_PROTOCOL_SHA = '831c996f989903ef857b251ef2b5baff5987f6e054f62c33a136c31cad586e93'
OLD_NAMES = frozenset(('account_upload_repair.py','blob_upload_repair.py',
    'blob_upload_transport.py','server_create_only.py','account_mode.py',
    'private_dataset.py','dataset_transport.py','kaggle_transport.py'))
NEW_NAMES = frozenset(('account_redirect_readback.py','redirect_readback.py','download_redirect.py'))


def pin(raw):
    return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}


def checked(root, name, expected, cap):
    if '/' in name or name in ('.','..'):
        raise ValueError('SOURCE_NAME')
    p = root / name
    if p.is_symlink():
        raise ValueError('SOURCE_SYMLINK')
    with p.open('rb') as f:
        raw = f.read(cap + 1)
    if len(raw) > cap or pin(raw) != expected:
        raise ValueError('SOURCE_IDENTITY')
    return raw


def release(root, expected):
    with (root / 'PROTOCOL.json').open('rb') as f:
        raw = f.read((64 << 10) + 1)
    if len(raw) > 64 << 10 or hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError('READBACK_PROTOCOL')
    p = json.loads(raw)
    if (p['status'] != 'FROZEN_FOR_ONE_ORIGINAL_REDIRECT_READBACK'
            or p['method'] != 'hepta.dataset.original-http302-readback.v1'
            or p['fixed_readonly_slot'] != 'redirect_readback_v1'
            or p['original_account_sha256'] != ACCOUNT_SHA
            or set(p['source_files']) != OLD_NAMES | NEW_NAMES):
        raise ValueError('READBACK_SCOPE')
    for name, q in p['source_files'].items():
        checked(root, name, q, 131072)
    old_raw = checked(root, 'ORIGINAL_WRITE_PROTOCOL.json', p['original_write_protocol'], 32768)
    if hashlib.sha256(old_raw).hexdigest() != ORIGINAL_PROTOCOL_SHA:
        raise ValueError('ORIGINAL_PROTOCOL_IDENTITY')
    old = json.loads(old_raw)
    if (old['status'] != 'FROZEN_FOR_ONE_SAVED_BLOB_UPLOAD_CONTINUATION'
            or old['original_account_sha256'] != ACCOUNT_SHA
            or set(old['source_files']) != OLD_NAMES
            or any(old['source_files'][n] != p['source_files'][n] for n in OLD_NAMES)):
        raise ValueError('ORIGINAL_SOURCE_CLOSURE')
    if any(n[:-3] in sys.modules for n in OLD_NAMES | NEW_NAMES if n != 'account_redirect_readback.py'):
        raise ValueError('FOREIGN_PRELOADED_SOURCE')
    return p, old


def main():
    os.umask(0o077)
    logging.disable(logging.CRITICAL)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('account')
    parser.add_argument('--protocol-sha256', required=True)
    parser.add_argument('--http-timeout', type=int, default=45)
    sub = parser.add_subparsers(dest='command', required=True)
    sub.add_parser('readback-once').add_argument('--request-id', required=True)
    a = parser.parse_args()
    root = Path(__file__).resolve().parent
    protocol, old = release(root, a.protocol_sha256)
    if a.http_timeout != protocol['http_timeout_seconds'] or a.http_timeout != 45:
        raise ValueError('READBACK_HTTP_TIMEOUT')
    sys.path.insert(0, str(root))
    names = ('account_mode','kaggle_transport','dataset_transport','private_dataset',
             'server_create_only','blob_upload_transport','blob_upload_repair',
             'download_redirect','redirect_readback')
    modules = {name:importlib.import_module(name) for name in names}
    for name, module in modules.items():
        if Path(module.__file__).resolve() != root / (name + '.py'):
            raise ValueError('SOURCE_IMPORT_ORIGIN')
    A, C, D, R = (modules[n] for n in
                 ('account_mode','server_create_only','download_redirect','redirect_readback'))
    original_terminals = {name:checked(root, name, q, 2 << 20)
                          for name,q in old['closed_terminal_pins'].items()}
    closed_owner = checked(root, 'CLOSED_READBACK_OWNER.original.json',
                           protocol['closed_terminal_pins']['owner'], 2 << 20)
    closed_native = checked(root, 'CLOSED_READBACK_NATIVE.original.json',
                            protocol['closed_terminal_pins']['native'], 2 << 20)
    original = A.load_original_account(Path.home() / A.ORIGINAL_ACCOUNT_RELATIVE, ACCOUNT_SHA)
    config = json.loads(original.CONFIG.read_text())
    entry, _ = original.invocation(a.account, 'batch', sys.argv[2:], config)
    for name in ('KAGGLE_API_TOKEN','KAGGLE_USERNAME','KAGGLE_KEY','KAGGLE_CONFIG_DIR'):
        os.environ.pop(name, None)
    transport = D.RedirectTransport(timeout=a.http_timeout,
        credentials_file=entry['credentials_file'], expected_username=entry['username'])
    transport._load_credentials = types.MethodType(original.isolated_oauth_load, transport)
    manager = R.RedirectReadback(transport, Path(entry['batch_state_dir']) / 'private_datasets_v1',
        source_sha256=ORIGINAL_PROTOCOL_SHA, original_pins=old['original_journal_pins'],
        prior_pins=old['prior_prefix_pins'], terminal_raws=original_terminals,
        terminal_pins=old['closed_terminal_pins'], readback_sha256=a.protocol_sha256,
        closed_pins=protocol['closed_journal_pins'], closed_owner_raw=closed_owner,
        closed_native_raw=closed_native, closed_terminal_pins=protocol['closed_terminal_pins'])
    with manager.locked():
        result = manager.observe(a.request_id)  # The unchanged complete Get/List/whole-SHA verification.
    print(json.dumps(modules['kaggle_transport'].scrub({'ok':True,'result':result}),
                     sort_keys=True, allow_nan=False))
    return 0 if result['status'] == 'PRIVATE_VERSION_1_WHOLE_INPUTS_VERIFIED' else 4


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except SystemExit:
        raise
    except Exception as exc:
        code = getattr(exc, 'code', 'REDIRECT_READBACK_ENTRY_FAILED')
        if not isinstance(code, str) or not code.replace('_','').isalnum():
            code = 'REDIRECT_READBACK_ENTRY_FAILED'
        print(json.dumps({'ok':False,'error':{'code':code,'type':type(exc).__name__}}))
        raise SystemExit(2)
