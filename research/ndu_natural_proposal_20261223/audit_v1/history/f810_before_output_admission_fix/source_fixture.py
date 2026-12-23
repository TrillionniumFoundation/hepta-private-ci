"""Independent source-only and identity fixtures; all runtime/bank evidence is mock."""
import base64
import hashlib
import json
from pathlib import Path
import zlib

from audit_fixture_io import FixtureBundle, canonical

CORE_SHA = 'cae065951c9e915448a5077bee0fd6491c6d45ccbf73d6da6e1ddb9327d55a64'
ENV_SHA = '363983cdb8f71767404cfc86a5d59cfaf5dbe9c68dd19ee2c5e0dd01df7b7821'
INITIAL = 'a20597953b27e4a501612dcc1d159ef64d82b5b0d37b9b352a14ff3d73bc134d'
BASE = 'd82b85c59d506f2f0005e37623a6cafdbea65ffe3b343338f58f3d9465c9a348'
PROFILE = 'private-ml-cpu600-as16g-art96m-v1'
CONTRACT = '5262a4deef15c0351b85daf87ff8afea07fc8582ce7f865f4adcae45cf7bf625'
BANK = dict(name='natural-bank.zip', bytes=2803293,
    sha256='173987dba2cc71f5bde849dc07b06d7b3b6d14143f4cb4737c02d4672d6d63e5')
ADAPTERS = ('zip_volumes.py', 'bank_archive.py', 'cloud_contract.py',
            'identity_retention.py', 'proposal_binding.py', 'cloud_runner.py')


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def identity(raw):
    return dict(bytes=len(raw), sha256=sha(raw))


def build_fixture(root, reader_sha, core_root):
    """Read source bytes only; synthetic entry is retained but never imported."""
    bundle = FixtureBundle(root)
    proposal = Path(__file__).resolve().parent.parent
    core_root = Path(core_root).absolute()
    snapshot_raw = (core_root/'SOURCE_ONLY_SNAPSHOT.json').read_bytes()
    if sha(snapshot_raw) != CORE_SHA:
        raise ValueError('Only the original fixed source snapshot, never bank data')
    snapshot = json.loads(snapshot_raw)
    environment = json.loads((proposal/'transport_v1'/'test_fixture_environment.json').read_bytes())
    if sha(canonical(environment)) != ENV_SHA:
        raise ValueError('Fixed qualified environment metadata only')
    bodies = {'adapter/CORE_SOURCE_SNAPSHOT.json':snapshot_raw}
    for name, item in snapshot['files'].items():
        raw = (core_root/'source'/name).read_bytes()
        if identity(raw) != item:
            raise ValueError('Every original core source byte required')
        bodies['core/'+name] = raw
    core_manifest = canonical(dict(schema='natural-phase-source-closure-v1',
        environment={k:environment[k] for k in ('python', 'packages')}, files=snapshot['files']))
    bodies['core/SOURCE_MANIFEST.json'] = core_manifest
    manifest_raw = (proposal/'PROPOSAL_SOURCE_MANIFEST.json').read_bytes()
    manifest = json.loads(manifest_raw)
    for name, item in manifest['files'].items():
        raw = (proposal/name).read_bytes()
        if identity(raw) != item:
            raise ValueError('Every reviewed new source byte required')
        bodies['proposal/'+name] = raw
    bodies['proposal/PROPOSAL_SOURCE_MANIFEST.json'] = manifest_raw
    for name in ADAPTERS:
        bodies['adapter/'+name] = (proposal/'transport_v1'/name).read_bytes()
    config = dict(schema='natural-proposal-private600-execution-v1',
        owning_task='SYNTHETIC-AUDITOR-NO-RUNTIME', mode='qualify-only', arm='phase_trainable',
        cooperative_seconds=576, resource_profile=PROFILE, resource_contract_sha256=CONTRACT,
        input_manifest_sha256=sha(b'SYNTHETIC PRIVATE INPUT DECLARATION, NO BANK READ'),
        bank_input=BANK, core_manifest_sha256=sha(core_manifest), environment=environment,
        expected_initial_sha256=INITIAL, expected_base_sha256=BASE,
        proposal_source_manifest_sha256=sha(manifest_raw),
        proposal_protocol_sha256=manifest['protocol_sha256'],
        numerical_protocol_sha256=manifest['numerical_protocol_sha256'],
        independent_reader_manifest_sha256=reader_sha, loss_qualification_input=None)
    payload = canonical(dict(schema='natural-proposal-private600-source-payload-v1', config=config,
        files={name:dict(identity(raw), text=raw.decode()) for name, raw in bodies.items()}))
    compressed = zlib.compress(payload, 9)
    entry = ("# SYNTHETIC ENVELOPE ONLY; NEVER EXECUTE\nBLOB = %r\nBLOB_SHA = %r\n"
             "raise RuntimeError('This fixture is not a scientific entry')\n" %
             (base64.b64encode(compressed).decode(), sha(compressed))).encode()
    config_raw = canonical(config)
    sources = {name:identity(raw) for name, raw in bodies.items()}
    build = dict(schema='natural-proposal-private600-source-build-v1', entry=identity(entry),
        core_snapshot_sha256=CORE_SHA, core_manifest_sha256=config['core_manifest_sha256'],
        proposal_source_manifest_sha256=config['proposal_source_manifest_sha256'],
        numerical_protocol_sha256=config['numerical_protocol_sha256'],
        independent_reader_manifest_sha256=reader_sha, source_files=len(sources),
        source_bytes=sum(x['bytes'] for x in sources.values()), source_envelope_bytes=len(payload),
        sources=sources, config_sha256=sha(config_raw),
        private_input_manifest_sha256=config['input_manifest_sha256'], mode='qualify-only',
        scientific_worker='proposal_worker.run', original_actual_generator_source_unchanged=True,
        original_scientific_worker_unchanged=False, environment_qualification=environment['qualification'],
        loss_qualification_input=None, environment_qualification_executed_by_builder=False,
        bank_payload_read=False, scientific_code_executed=False, remote_write=False,
        process_request_created=False, execution_authorized=False)
    for name, raw in bodies.items():
        bundle.write('evidence/source/'+name, raw)
    bundle.write('evidence/source/ENTRY.py', entry)
    bundle.write('evidence/execution_binding.json', config_raw)
    bundle.save('evidence/source_identities.json', sources)
    bundle.save('FIXTURE_SCOPE.json', dict(synthetic=True, no_entry_executed=True,
        bank_or_scientific_results_read=False, only_reviewed_source_bytes_and_public_environment_metadata=True,
        native_owner_input_declaration_and_executed_instruction_stream_mocked=True))
    return bundle, config, config_raw, build, canonical(build)


def identity_fixture(bundle, config, binding):
    """Synthetic 295-entry metadata only; no corresponding bank file is read."""
    sources = bundle.json('evidence/source_identities.json')
    names = ['BANK_MANIFEST.json', 'result.json']+['synthetic/file_%03d.bin'%i for i in range(293)]
    bank = {name:dict(name=name, bytes=9000, sha256=sha(('SYNTHETIC '+name).encode())) for name in names}
    bank[names[-1]]['bytes'] += 2766359-sum(row['bytes'] for row in bank.values())
    bank_hash = sha(canonical(bank))
    expected = config['environment']
    qualified = dict(python=expected['python']+' SYNTHETIC NO IMPORT', packages=expected['packages'],
        actual_module_versions=expected['packages'], module_entry_identities=expected['module_entry_identities'],
        qualification=expected['qualification'], whole_dependency_package_identity_claimed=False)
    scientific = {k:qualified[k] for k in ('python', 'packages', 'actual_module_versions', 'module_entry_identities')}
    scientific.update(entire_dependency_package_rehash_claimed=False, torch_version='2.14.1+cpu',
        torch_num_threads=1, torch_num_interop_threads=1, foundation_encoder_loaded=False)
    before = dict(source_files=sources, bank_files=bank,
        entry_source={k:bundle.files['evidence/source/ENTRY.py'][k] for k in ('bytes', 'sha256')},
        core_manifest_sha256=config['core_manifest_sha256'], environment=qualified,
        private_inputs={BANK['name']:{k:BANK[k] for k in ('bytes', 'sha256')}},
        proposal_source_manifest_sha256=config['proposal_source_manifest_sha256'])
    details = dict(source_names_seen=sorted(sources), source_second_names_seen=sorted(sources),
        bank_names_seen=sorted(bank), bank_second_names_seen=sorted(bank))
    stamp = sha(canonical(before))
    proof = dict(schema='natural-proposal-private600-identity-proof-v1', status='passed',
        before_complete=True, after_complete=True, before=before, after=before,
        before_details=details, after_details=details,
        admission_observations=dict(files=sources, details={k:details[k] for k in
            ('source_names_seen', 'source_second_names_seen')}), before_sha256=stamp, after_sha256=stamp,
        verified=dict(source_files=len(sources), bank_files=295, bank_bytes=2766359,
            bank_identity_sha256=bank_hash, before_sha256=stamp, after_sha256=stamp,
            entry_source_sha256=binding['entry_sha256']))
    bundle.save('identity_checks.json', proof)
    bundle.save('identity_before.json', dict(snapshot=before, details=details, sha256=stamp))
    bundle.save('environment.json', dict(qualified=qualified, scientific=scientific))
    bundle.save('evidence/full_bank_hash_admission.json', dict(files=295, original_bytes=2766359,
        bank_manifest_sha256=bank['BANK_MANIFEST.json']['sha256'], original_result_sha256=bank['result.json']['sha256'],
        transport=BANK, all_original_file_bytes_verified=True, semantic_target_or_vector_decodes=0))
    return dict(BANK_IDENTITY=bank_hash, BANK_MANIFEST=bank['BANK_MANIFEST.json']['sha256'],
                BANK_RESULT=bank['result.json']['sha256'])


def receipt_fixture(root, source_config):
    """Schema-only prior-admission fixture, never a real independent science receipt."""
    bundle = FixtureBundle(root)
    config = json.loads(json.dumps(source_config))
    counts = dict(scalar_batched_rows=38, loss_formula_sites=38, loss_formula_gradient_coordinates=3,
        f32_f64_gradient_blocks=2, finite_difference_directions=8,
        finite_difference_objectives=32, adam_steps=6, adam_active_coordinates=2)
    value = dict(schema='natural-proposal-loss-admission-v1', passed=True, mode='qualify-only',
        proposal_source_manifest_sha256=config['proposal_source_manifest_sha256'],
        numerical_protocol_sha256=config['numerical_protocol_sha256'], core_snapshot_sha256=CORE_SHA,
        core_manifest_sha256=config['core_manifest_sha256'], environment_identity_sha256=ENV_SHA,
        bank_manifest_sha256='c7fab5b1b86aef45aa2cadd047f01e097899abeaa6365f806007fc6fb88898fc',
        initial_checkpoint_sha256=INITIAL, original_archive=dict(bytes=1,sha256=sha(b'SYNTHETIC ARCHIVE')),
        independent_audit=dict(bytes=1,sha256=sha(b'SYNTHETIC AUDIT'),
            source_manifest_sha256=config['independent_reader_manifest_sha256']),
        complete_collection=dict(passed=True, full_original_files=30,
            two_durable_copies_verified=True, original_logs_retained=True),
        optimizer_updates=0, evaluation_payload_reads=0, qualified_case_counts=counts,
        science_replayed_by_auditor=False)
    raw = canonical(value)
    config.update(mode='capability-train', loss_qualification_input=dict(name='loss-qualification.json', **identity(raw)))
    bundle.write('evidence/loss_qualification.original.json', raw)
    bundle.save('FIXTURE_SCOPE.json', dict(synthetic=True, all_prior_archive_audit_collection_claims_mocked=True,
        no_producer_or_independent_science_pass_claimed=True))
    report = dict(external_loss_admission=dict(input_identity=config['loss_qualification_input'],
        independent_audit=value['independent_audit'], original_archive=value['original_archive'],
        science_replayed_by_worker=False, verified_against_complete_source_bindings=True))
    return bundle, config, report
