"""Immutable source/prior-stage identities; no bank target traversal."""
import hashlib
import json
from pathlib import Path

CORE_SHA='23328a5c4d5feb460cc2e21a4bd338cd9dcb16f82033e935092ced817d84e526'
ENV_SHA='f76f64b67242e0ccc61ef2cca5bccfe5f7f2213ec38409429ee974a1b2440356'
CORE_COMMIT='a20f39b0358bfd516f9cd217b08cdde7f583448b'
PREP_SHA='364f447e3163b0b9aa36856f77067af8e7b01e7fbdf7c2d217d8184ce622514b'
OLD_MANIFESTS={'train':'61db9bf962faafb793d244f785e2cd31b359fd57a2d53bc4e425d61cc1db4db4',
               'eval':'3c990203bb787c470d6f6a2c8f8224ca1581d10fdccecfea022aaa746c1f72aa'}


def digest(raw):
    return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}


def relative(name):
    p=Path(name)
    if not name or p.is_absolute() or '..' in p.parts or str(p)!=name:
        raise ValueError('Canonical nonempty source-relative member')
    return p


def read(path,expected=None):
    p=Path(path)
    if p.is_symlink() or not p.is_file() or p.stat().st_nlink!=1:
        raise ValueError('Regular single-link original required')
    raw=p.read_bytes()
    actual=digest(raw)
    if expected is not None and (actual['sha256']!=expected if isinstance(expected,str) else actual!=expected):
        raise ValueError('Frozen original changed: '+p.name)
    return raw


def json_read(path,expected=None):
    return json.loads(read(path,expected))


def verify_sources(root,expected_sha):
    root=Path(root)
    manifest=json_read(root/'SOURCE_MANIFEST.json',expected_sha)
    if manifest.get('schema')!='natural-static-root-source-freeze-v1':
        raise ValueError('Independent new static profile source manifest')
    checked={}
    for name,identity in manifest['files'].items():
        checked[name]=digest(read(root/relative(name),identity))
    core=json_read(root/'vendor/core/SOURCE_MANIFEST.json',CORE_SHA)
    for name,identity in core['files'].items():
        if checked.get('vendor/core/'+name)!=identity:
            raise ValueError('Complete unchanged original core closure required')
    pins=json_read(root/'vendor/core/UPSTREAM_PINS.json')
    for name,identity in pins['files'].items():
        if checked.get('vendor/upstream/'+name)!=identity:
            raise ValueError('Complete unchanged original upstream closure required')
    read(root/'ENVIRONMENT_LOCK.json',ENV_SHA)
    return checked


def preparation(root):
    root=Path(root)
    manifest=json_read(root/'FILE_MANIFEST.json',PREP_SHA)
    complete=json_read(root/'COMPLETE.json',manifest['files']['COMPLETE.json'])
    if complete.get('completed') is not True or complete.get('phase')!='prepare':
        raise ValueError('Original completed preparation required')
    from static_policy import MODEL_SHA, MODEL_BYTES
    identity={'bytes':MODEL_BYTES,'sha256':MODEL_SHA}
    if complete['candidate_parameters']['memory_anchor']!=identity:
        raise ValueError('Exact original complete memory anchor required')
    for name in ('checkpoints/anchor.words','checkpoints/anchor.json'):
        read(root/name,manifest['files'][name])
    return identity


def verify_stored_files(store):
    for name,identity in store.files.items():
        read(store.root/relative(name),identity)


def prior_training(root,manifest_sha,selection_sha,profile_source_sha):
    """Called before any eval observation/target; verify retained outputs, never use as generation input."""
    from static_policy import select,PROFILE,PLANS,MODEL_SHA
    root=Path(root)
    manifest=json_read(root/'FILE_MANIFEST.json',manifest_sha)
    for name,identity in manifest['files'].items():
        read(root/relative(name),identity)
    if 'FAILURE.json' in manifest['files']:
        raise ValueError('Failed prior phase is not an evaluation predecessor')
    complete=json_read(root/'COMPLETE.json',manifest['files']['COMPLETE.json'])
    if (complete.get('completed') is not True or complete.get('phase')!='train'
            or complete['profile']!=PROFILE or complete['profile_source_sha256']!=profile_source_sha
            or complete['model_sha256']!=MODEL_SHA or complete['plans']!=list(PLANS)):
        raise ValueError('Same frozen static-profile complete training predecessor')
    selected=json_read(root/'TRAIN_SELECTION.json',selection_sha)
    if manifest['files']['TRAIN_SELECTION.json']['sha256']!=selection_sha:
        raise ValueError('Selection not bound by completed training manifest')
    panels=json_read(root/'PANELS.json',manifest['files']['PANELS.json'])
    if selected['decision']!=select(panels) or selected['target_split']!='train':
        raise ValueError('Stored new training decision differs from complete retained panels')
    return selected
