"""Verify the complete fixed-pair source/input closure without importing ML."""
import hashlib
from pathlib import Path

import bank_archive as bank
import cloud_contract as contract
import heldout_checkpoints as cp

ADAPTER_FILES = {'bank_archive.py','zip_volumes.py','eval_identity.py','cloud_contract.py',
                 'eval_binding.py','cloud_runner.py','heldout_checkpoints.py','CORE_SOURCE_SNAPSHOT.json'}
HELDOUT_FILES = {'heldout_worker.py','heldout_summary.py','heldout_store.py','HELDOUT_EVAL_PROTOCOL.json'}
MANIFEST = 'heldout/HELDOUT_SOURCE_MANIFEST.json'


def identity(raw):
    return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())


def validate_sources(root, config, expected):
    root = Path(root)
    contract.validate_config(config)
    snapshot_raw = bank.read(root/'adapter/CORE_SOURCE_SNAPSHOT.json',65536)
    if identity(snapshot_raw)['sha256'] != contract.CORE_SNAPSHOT_SHA:
        raise ValueError('Original 21-core snapshot changed')
    core = bank.parse(snapshot_raw)
    if core.get('schema') != 'natural-phase-source-only-snapshot-v1' or len(core.get('files',{})) != 21:
        raise ValueError('Original complete 21-core namespace')
    core_manifest = bank.read(root/'core/SOURCE_MANIFEST.json',65536)
    if identity(core_manifest)['sha256'] != contract.CORE_MANIFEST_SHA:
        raise ValueError('Original qualified core manifest')
    cm = bank.parse(core_manifest)
    if cm.get('files') != core['files'] or cm.get('environment') != {
            k:config['environment'][k] for k in ('python','packages')}:
        raise ValueError('Unchanged core files and actual environment required')
    raw = bank.read(root/MANIFEST,65536)
    if identity(raw)['sha256'] != config['source_manifest_sha256']:
        raise ValueError('Exact new source closure differs from request')
    manifest = bank.parse(raw)
    fields = {'schema','files','core_snapshot_sha256','core_manifest_sha256',
              'protocol_sha256','checkpoint_identities'}
    names = {'core/'+n for n in core['files']} | {'core/SOURCE_MANIFEST.json'}
    names |= {'adapter/'+n for n in ADAPTER_FILES} | {'heldout/'+n for n in HELDOUT_FILES}
    if (type(manifest) is not dict or set(manifest) != fields
            or manifest['schema'] != 'fixed-pair-eval-source-closure-v1'
            or manifest['core_snapshot_sha256'] != contract.CORE_SNAPSHOT_SHA
            or manifest['core_manifest_sha256'] != contract.CORE_MANIFEST_SHA
            or manifest['protocol_sha256'] != contract.PROTOCOL_SHA
            or manifest['checkpoint_identities'] != {'initial':cp.INITIAL,'head8':cp.HEAD8}
            or set(manifest.get('files',{})) != names
            or set(expected) != names | {MANIFEST}):
        raise ValueError('Exact independent eval source schema/namespace/pins')
    for name,row in manifest['files'].items():
        if (type(row) is not dict or set(row) != {'bytes','sha256'}
                or type(row['bytes']) is not int or not 0 < row['bytes'] <= 262144
                or not contract.digest(row['sha256'])
                or expected.get(name) != row or identity(bank.read(root/name,262144)) != row):
            raise ValueError('Complete immutable eval source original differs: '+name)
    if expected.get(MANIFEST) != identity(raw) or len(expected) > 48 or sum(
            r['bytes'] for r in expected.values()) > 512*1024:
        raise ValueError('Full bounded source bytes including manifest')
    for name,row in core['files'].items():
        if manifest['files']['core/'+name] != row:
            raise ValueError('Scientific core source must remain byte-identical')
    if (manifest['files']['core/SOURCE_MANIFEST.json']['sha256'] != contract.CORE_MANIFEST_SHA
            or manifest['files']['adapter/CORE_SOURCE_SNAPSHOT.json']['sha256'] != contract.CORE_SNAPSHOT_SHA
            or manifest['files']['heldout/HELDOUT_EVAL_PROTOCOL.json']['sha256'] != contract.PROTOCOL_SHA):
        raise ValueError('Protocol/core pins changed')
    return manifest


def private_input_snapshot(inputs, config, observed):
    rows = contract.private_input_rows(config)
    if sorted(p.name for p in Path(inputs).iterdir()) != [row['name'] for row in rows]:
        raise ValueError('Private input namespace changed')
    for row in rows:
        raw = bank.read(Path(inputs)/row['name'],row['bytes'])
        observed[row['name']] = identity(raw)
        if observed[row['name']] != {k:row[k] for k in ('bytes','sha256')}:
            raise ValueError('Private input original changed: '+row['name'])


def checkpoint_snapshot(root, observed):
    root = Path(root)
    expected = {'initial.f32le':cp.INITIAL,'head8.f32le':cp.HEAD8,
                'initial.layout.json':cp.LAYOUTS['initial'],'head8.layout.json':cp.LAYOUTS['head8']}
    if sorted(p.name for p in root.iterdir()) != sorted(expected):
        raise ValueError('Complete checkpoint original namespace changed')
    for name,row in expected.items():
        observed[name] = identity(bank.read(root/name,row['bytes']))
        if observed[name] != row:
            raise ValueError('Complete retained checkpoint original changed: '+name)
