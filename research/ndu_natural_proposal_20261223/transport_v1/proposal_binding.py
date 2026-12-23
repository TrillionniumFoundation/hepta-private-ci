"""Source-only closure checks and externally audited loss-admission binding."""
import hashlib
from pathlib import Path

import bank_archive as bank
import cloud_contract as contract
from zip_volumes import ZIP_BYTES

IMPLEMENTATION_MANIFEST_SHA = '52b121eb7d8b556dbd6a6c9a1af296f8376caedaddc53f0d7ad2cb534fc36f0e'
IMPLEMENTATION_FILES = {
    'proposal_types.py', 'proposal_sites.py', 'proposal_constraints.py',
    'proposal_numerics.py', 'proposal_training.py', 'proposal_adam_reference.py',
    'proposal_qualify_loss.py', 'proposal_constraint_fixture.py',
    'qualify_proposal_constraints.py', 'CONSTRAINT_QUALIFICATION_PROTOCOL.json',
    'NUMERICAL_QUALIFICATION_PROTOCOL.json', 'IMPLEMENTATION_SPEC.json',
    'IMPLEMENTATION_INTERFACE_ZH.md'}
PROPOSAL_FILES = IMPLEMENTATION_FILES | {
    'IMPLEMENTATION_SOURCE_MANIFEST.json', 'proposal_worker.py',
    'proposal_store.py', 'PROTOCOL_DRAFT.json'}

IMPLEMENTATION_SHA = '2a57301a430bea579746555765323a69ecc9a7f0b7e5703d9c16d6b60d9be6c7'
MANIFEST_NAME = 'PROPOSAL_SOURCE_MANIFEST.json'


def identity(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def manifest(raw):
    if len(raw) > 65536:
        raise ValueError('Bounded proposal source manifest required')
    value = bank.parse(raw)
    fields = {'schema', 'files', 'core_snapshot_sha256', 'protocol_sha256',
              'numerical_protocol_sha256', 'implementation_spec_sha256',
              'implementation_manifest_sha256'}
    if (not isinstance(value, dict) or set(value) != fields
            or value['schema'] != 'natural-proposal-source-closure-v1'
            or value['core_snapshot_sha256'] != contract.CORE_SNAPSHOT_SHA
            or value['protocol_sha256'] != contract.PARENT_PROTOCOL_SHA
            or value['numerical_protocol_sha256'] != contract.NUMERICAL_PROTOCOL_SHA
            or value['implementation_spec_sha256'] != IMPLEMENTATION_SHA
            or value['implementation_manifest_sha256'] != IMPLEMENTATION_MANIFEST_SHA
            or not isinstance(value['files'], dict) or set(value['files']) != PROPOSAL_FILES):
        raise ValueError('Exact original-core/new-proposal source manifest required')
    for name, row in value['files'].items():
        if (not isinstance(row, dict) or set(row) != {'bytes', 'sha256'}
                or type(row['bytes']) is not int or not 0 < row['bytes'] <= 262144
                or not contract.digest(row['sha256'])):
            raise ValueError('Exact proposal source descriptor required: '+name)
    for name, expected in (
            ('PROTOCOL_DRAFT.json', contract.PARENT_PROTOCOL_SHA),
            ('NUMERICAL_QUALIFICATION_PROTOCOL.json', contract.NUMERICAL_PROTOCOL_SHA),
            ('IMPLEMENTATION_SPEC.json', IMPLEMENTATION_SHA),
            ('IMPLEMENTATION_SOURCE_MANIFEST.json', IMPLEMENTATION_MANIFEST_SHA)):
        if value['files'][name]['sha256'] != expected:
            raise ValueError('Prospective scientific protocol/specification changed')
    return value


def implementation_link(value, raw):
    if identity(raw)['sha256'] != IMPLEMENTATION_MANIFEST_SHA:
        raise ValueError('Original 13-file implementation manifest changed')
    implementation = bank.parse(raw)
    if (implementation.get('schema') != 'natural-finite-proposal-implementation-source-v1'
            or implementation.get('old_draft_sha256') != contract.PARENT_PROTOCOL_SHA
            or set(implementation.get('files', {})) != IMPLEMENTATION_FILES
            or any(implementation['files'][name] != value['files'][name]
                   for name in IMPLEMENTATION_FILES)):
        raise ValueError('Original implementation manifest/source boundary differs')


def validate_sources(source_root, config, source_identities):
    root = Path(source_root)/'proposal'
    raw = bank.read(root/MANIFEST_NAME, 65536)
    if identity(raw)['sha256'] != config['proposal_source_manifest_sha256']:
        raise ValueError('Embedded proposal manifest differs from execution binding')
    value = manifest(raw)
    names = {'proposal/'+name for name in PROPOSAL_FILES | {MANIFEST_NAME}}
    if {name for name in source_identities if name.startswith('proposal/')} != names:
        raise ValueError('Proposal source closure has additional or missing names')
    for name, expected in value['files'].items():
        if (source_identities['proposal/'+name] != expected
                or identity(bank.read(root/name, 262144)) != expected):
            raise ValueError('Proposal source original differs: '+name)
    implementation_link(value, bank.read(root/'IMPLEMENTATION_SOURCE_MANIFEST.json', 65536))
    return value


def qualification_counts(numerical_protocol):
    """Exact finite counts, derived only from the SHA-pinned prospective JSON."""
    return dict(
        scalar_batched_rows=numerical_protocol['scalar_batched']['rows'],
        loss_formula_sites=numerical_protocol['loss_formula_fixture']['sites'],
        loss_formula_gradient_coordinates=len(
            numerical_protocol['loss_formula_fixture']['gradient_coordinates']),
        f32_f64_gradient_blocks=2,
        finite_difference_directions=numerical_protocol['finite_difference']['directions'],
        finite_difference_objectives=(numerical_protocol['finite_difference']['directions'] *
            numerical_protocol['finite_difference']['objective_values_per_direction']),
        adam_steps=numerical_protocol['adam_arithmetic']['steps'],
        adam_active_coordinates=numerical_protocol['adam_arithmetic']['active_synthetic_coordinates'])


def verify_loss_admission(raw, config, numerical_raw):
    """Verify an external derived receipt; never manufacture or replay its audit."""
    contract.validate_config(config)
    if config['mode'] != 'capability-train':
        raise ValueError('Only training may consume an earlier loss admission')
    expected = config['loss_qualification_input']
    if (len(raw) > 16384 or identity(raw) != {k: expected[k] for k in ('bytes', 'sha256')}
            or identity(numerical_raw)['sha256'] != config['numerical_protocol_sha256']):
        raise ValueError('Pinned complete loss admission or numerical protocol differs')
    value = bank.parse(raw)
    fields = {'schema', 'passed', 'mode', 'proposal_source_manifest_sha256',
        'numerical_protocol_sha256', 'core_snapshot_sha256', 'core_manifest_sha256',
        'environment_identity_sha256', 'bank_manifest_sha256', 'initial_checkpoint_sha256',
        'original_archive', 'independent_audit', 'complete_collection', 'optimizer_updates',
        'evaluation_payload_reads', 'qualified_case_counts', 'science_replayed_by_auditor'}
    pins = dict(proposal_source_manifest_sha256=config['proposal_source_manifest_sha256'],
        numerical_protocol_sha256=config['numerical_protocol_sha256'],
        core_snapshot_sha256=contract.CORE_SNAPSHOT_SHA,
        core_manifest_sha256=config['core_manifest_sha256'],
        environment_identity_sha256=contract.ENVIRONMENT_SHA,
        bank_manifest_sha256=bank.BANK_SHA,
        initial_checkpoint_sha256=config['expected_initial_sha256'])
    if (not isinstance(value, dict) or set(value) != fields
            or value['schema'] != 'natural-proposal-loss-admission-v1'
            or value['passed'] is not True or value['mode'] != 'qualify-only'
            or value['science_replayed_by_auditor'] is not False
            or any(value.get(name) != pin for name, pin in pins.items())
            or any(type(value[name]) is not int or value[name] != 0
                   for name in ('optimizer_updates', 'evaluation_payload_reads'))):
        raise ValueError('Complete independent loss admission/source/no-update binding required')
    archive, audit = value['original_archive'], value['independent_audit']
    for descriptor, fields, cap in ((archive, {'bytes', 'sha256'}, ZIP_BYTES),
            (audit, {'bytes', 'sha256', 'source_manifest_sha256'}, 96*1024**2)):
        if (not isinstance(descriptor, dict) or set(descriptor) != fields
                or type(descriptor['bytes']) is not int or not 0 < descriptor['bytes'] <= cap
                or not contract.digest(descriptor['sha256'])):
            raise ValueError('Exact original qualification archive/audit identities required')
    if audit['source_manifest_sha256'] != config['independent_reader_manifest_sha256']:
        raise ValueError('Independently frozen reader differs')
    collected = value['complete_collection']
    if (not isinstance(collected, dict) or set(collected) != {'passed', 'full_original_files',
            'two_durable_copies_verified', 'original_logs_retained'}
            or type(collected['full_original_files']) is not int
            or collected['full_original_files'] != 30
            or any(collected[name] is not True for name in
                   ('passed', 'two_durable_copies_verified', 'original_logs_retained'))):
        raise ValueError('Complete native originals/logs and two durable copies required')
    counts = qualification_counts(bank.parse(numerical_raw))
    if (value['qualified_case_counts'] != counts
            or any(type(v) is not int for v in value['qualified_case_counts'].values())):
        raise ValueError('Every fixed numerical qualification case must be accounted for')
    return value


def private_input_snapshot(inputs, config, observed):
    """Hash all original transport inputs on both sides of the new worker."""
    rows = contract.private_input_rows(config)
    if sorted(p.name for p in Path(inputs).iterdir()) != [row['name'] for row in rows]:
        raise ValueError('Private input namespace changed')
    for row in rows:
        raw = bank.read(Path(inputs)/row['name'], row['bytes'])
        observed[row['name']] = identity(raw)
        if observed[row['name']] != {key: row[key] for key in ('bytes', 'sha256')}:
            raise ValueError('Original private input bytes changed: '+row['name'])
