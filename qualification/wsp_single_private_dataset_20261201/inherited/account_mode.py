#!/usr/bin/env python3
"""Formal private Dataset account mode, retaining the installed OAuth guard."""
import argparse
import hashlib
import importlib.util
import json
import logging
import os
from pathlib import Path
import sys
import types

ORIGINAL_ACCOUNT_SHA = '0b1b3c0650b81f33cc0ddcb0ea7f232e0e2004ee87ce49672b94b0ee138f8c70'
ORIGINAL_ACCOUNT_RELATIVE = '.local/share/hepta-kaggle/multiaccount-reservation-retirement-6462/account_launcher.py'

def load_original_account(path, expected_sha=ORIGINAL_ACCOUNT_SHA):
    path=Path(path);raw=path.read_bytes()
    if len(raw)>65536 or hashlib.sha256(raw).hexdigest()!=expected_sha:
        raise ValueError('ORIGINAL_ACCOUNT_SOURCE_CHANGED')
    spec=importlib.util.spec_from_file_location('qualified_original_kaggle_account',path)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    return module

def release_identity(root):
    raw=(root/'PROTOCOL.json').read_bytes();protocol=json.loads(raw)
    if protocol.get('status')!='FROZEN_FOR_ONE_PRIVATE_DATASET_RELEASE':
        raise ValueError('DATASET_RELEASE_NOT_FROZEN')
    for name,pin in protocol['source_sha256'].items():
        if '/' in name or name not in ('account_mode.py','private_dataset.py','dataset_transport.py','kernel_metadata.py','kaggle_transport.py'):
            raise ValueError('DATASET_SOURCE_NAME')
        code=(root/name).read_bytes()
        if len(code)!=pin['bytes'] or hashlib.sha256(code).hexdigest()!=pin['sha256']:
            raise ValueError('DATASET_SOURCE_CHANGED')
    if set(protocol['source_sha256'])!={'account_mode.py','private_dataset.py','dataset_transport.py','kernel_metadata.py','kaggle_transport.py'}:
        raise ValueError('DATASET_SOURCE_CLOSURE')
    if protocol['original_account_sha256']!=ORIGINAL_ACCOUNT_SHA:
        raise ValueError('ORIGINAL_ACCOUNT_IDENTITY')
    return hashlib.sha256(raw).hexdigest()

def main():
    os.umask(0o077);logging.disable(logging.CRITICAL)
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('account',choices=('qiqian','tomas','sunfo'))
    p.add_argument('--http-timeout',type=int,default=45)
    sub=p.add_subparsers(dest='command',required=True)
    c=sub.add_parser('create');c.add_argument('--request-id',required=True);c.add_argument('--manifest',type=Path,required=True)
    c=sub.add_parser('observe');c.add_argument('--request-id',required=True)
    c=sub.add_parser('inspect');c.add_argument('--request-id',required=True)
    c=sub.add_parser('kernel-metadata');c.add_argument('--request-id',required=True)
    c.add_argument('--notebook-ref',required=True);c.add_argument('--version',type=int,required=True);c.add_argument('--source-sha256',required=True)
    a=p.parse_args()
    release=Path(__file__).resolve().parent
    source_sha=release_identity(release)
    original=load_original_account(Path.home()/ORIGINAL_ACCOUNT_RELATIVE)
    config=json.loads(original.CONFIG.read_text())
    # Retain the exact installed override-denial and account-selection function.
    entry,_=original.invocation(a.account,'batch',sys.argv[2:],config)
    for name in ('KAGGLE_API_TOKEN','KAGGLE_USERNAME','KAGGLE_KEY','KAGGLE_CONFIG_DIR'):
        os.environ.pop(name,None)
    from dataset_transport import DatasetTransport
    from private_dataset import DatasetManager
    from kaggle_transport import scrub
    transport=DatasetTransport(timeout=a.http_timeout,credentials_file=entry['credentials_file'],expected_username=entry['username'])
    transport._load_credentials=types.MethodType(original.isolated_oauth_load,transport)
    state=Path(entry['batch_state_dir'])/'private_datasets_v1'
    manager=DatasetManager(transport,state,source_sha256=source_sha)
    with manager.locked():
        if a.command=='create':
            with a.manifest.open('rb') as f:raw=f.read((1<<20)+1)
            result=manager.create(a.request_id,raw)
        elif a.command=='observe':result=manager.observe(a.request_id)
        elif a.command=='inspect':manager._load(a.request_id);result=manager._public()
        else:
            from kernel_metadata import observe_kernel
            result=observe_kernel(transport,state,a.request_id,a.notebook_ref,a.version,a.source_sha256,source_sha)
    print(json.dumps(scrub({'ok':True,'result':result}),sort_keys=True,allow_nan=False))
    return 0 if result['status'] in ('CREATE_ACK_PENDING_READBACK','PRIVATE_VERSION_1_WHOLE_INPUTS_VERIFIED','ORIGINAL_VERSION_SOURCE_METADATA_VERIFIED') else 4

if __name__=='__main__':
    try:raise SystemExit(main())
    except SystemExit:raise
    except Exception as exc:
        code=getattr(exc,'code','ACCOUNT_DATASET_MODE_FAILED')
        if not isinstance(code,str) or not code.replace('_','').isalnum():code='ACCOUNT_DATASET_MODE_FAILED'
        print(json.dumps({'ok':False,'error':{'code':code,'type':type(exc).__name__}}))
        raise SystemExit(2)
