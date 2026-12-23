"""Independently bind the root-derived prior loss admission, not a native record."""
from audit_bundle import digest, need, sha
from audit_proposal_bindings import CORE_SHA, ENV_SHA, INITIAL_SHA, NUMERIC_SHA
from audit_proposal_numeric import same

BANK_MANIFEST = 'c7fab5b1b86aef45aa2cadd047f01e097899abeaa6365f806007fc6fb88898fc'
QUALIFICATION_COUNTS = dict(scalar_batched_rows=38, loss_formula_sites=38,
    loss_formula_gradient_coordinates=3, f32_f64_gradient_blocks=2,
    finite_difference_directions=8, finite_difference_objectives=32,
    adam_steps=6, adam_active_coordinates=2)


def inputs(config):
    rows = [config['bank_input']]
    if config['loss_qualification_input'] is not None:
        rows.append(config['loss_qualification_input'])
    return sorted(rows, key=lambda row:row['name'])


def loss_admission(bundle, config, report):
    if config['mode'] == 'qualify-only':
        same(report['external_loss_admission'], None, 'Qualification consumes no earlier loss receipt')
        need('evidence/loss_qualification.original.json' not in bundle.files, 'No undeclared qualification receipt')
        return None
    raw = bundle.read('evidence/loss_qualification.original.json', 16384)
    item = config['loss_qualification_input']
    need(len(raw) == item['bytes'] and sha(raw) == item['sha256'], 'Full externally pinned prior loss admission')
    value = bundle.json('evidence/loss_qualification.original.json', 16384)
    fields = {'schema', 'passed', 'mode', 'proposal_source_manifest_sha256',
        'numerical_protocol_sha256', 'core_snapshot_sha256', 'core_manifest_sha256',
        'environment_identity_sha256', 'bank_manifest_sha256', 'initial_checkpoint_sha256',
        'original_archive', 'independent_audit', 'complete_collection', 'optimizer_updates',
        'evaluation_payload_reads', 'qualified_case_counts', 'science_replayed_by_auditor'}
    need(type(value) is dict and set(value) == fields, 'Complete root-derived admission schema')
    expected = dict(schema='natural-proposal-loss-admission-v1', passed=True, mode='qualify-only',
        proposal_source_manifest_sha256=config['proposal_source_manifest_sha256'],
        numerical_protocol_sha256=NUMERIC_SHA, core_snapshot_sha256=CORE_SHA,
        core_manifest_sha256=config['core_manifest_sha256'], environment_identity_sha256=ENV_SHA,
        bank_manifest_sha256=BANK_MANIFEST, initial_checkpoint_sha256=INITIAL_SHA,
        optimizer_updates=0, evaluation_payload_reads=0, qualified_case_counts=QUALIFICATION_COUNTS,
        science_replayed_by_auditor=False,
        complete_collection=dict(passed=True, full_original_files=30,
            two_durable_copies_verified=True, original_logs_retained=True))
    for key, target in expected.items():
        same(value[key], target, 'Frozen complete independent qualification admission field')
    for name, keys, cap in (
            ('original_archive', {'bytes', 'sha256'}, 98041856),
            ('independent_audit', {'bytes', 'sha256', 'source_manifest_sha256'}, 100663296)):
        row = value[name]
        need(type(row) is dict and set(row) == keys and type(row['bytes']) is int
             and 0 < row['bytes'] <= cap and digest(row['sha256']), 'Bounded complete prior original identity')
    need(value['independent_audit']['source_manifest_sha256'] == config['independent_reader_manifest_sha256'],
         'Prior independently frozen new reader identity')
    same(report['external_loss_admission'], dict(input_identity=item,
        independent_audit=value['independent_audit'], original_archive=value['original_archive'],
        science_replayed_by_worker=False, verified_against_complete_source_bindings=True),
        'Worker consumed the exact separately retained prior admission')
    return dict(receipt_sha256=sha(raw), receipt_bytes=len(raw), independent_audit=value['independent_audit'],
        original_archive=value['original_archive'], qualified_case_counts=QUALIFICATION_COUNTS,
        root_derived_receipt_not_native_record=True,
        prior_science_and_collection_not_reexecuted_by_this_training_audit=True)
