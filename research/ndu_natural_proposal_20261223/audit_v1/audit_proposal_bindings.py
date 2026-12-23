"""New source/config/entry closure binding, without executing embedded source."""
import ast
import base64
import json
import zlib

from audit_bundle import canonical, digest, need, parse, relative, sha
from audit_proposal_numeric import same

CORE_SHA = 'cae065951c9e915448a5077bee0fd6491c6d45ccbf73d6da6e1ddb9327d55a64'
PARENT_SHA = 'f4c1106bf1d0f3bd1393c16093bcaf552cd3cc8d454c9ab85d73c639fe6e1de5'
NUMERIC_SHA = 'f1ffb139ea489aafa42a0266be13f43e03b80afd25a1d31906c2d1c29d806136'
IMPLEMENTATION_SHA = '52b121eb7d8b556dbd6a6c9a1af296f8376caedaddc53f0d7ad2cb534fc36f0e'
SPEC_SHA = '2a57301a430bea579746555765323a69ecc9a7f0b7e5703d9c16d6b60d9be6c7'
ENV_SHA = '363983cdb8f71767404cfc86a5d59cfaf5dbe9c68dd19ee2c5e0dd01df7b7821'
INITIAL_SHA = 'a20597953b27e4a501612dcc1d159ef64d82b5b0d37b9b352a14ff3d73bc134d'
BASE_SHA = 'd82b85c59d506f2f0005e37623a6cafdbea65ffe3b343338f58f3d9465c9a348'
PROFILE = 'private-ml-cpu600-as16g-art96m-v1'
CONTRACT_SHA = '5262a4deef15c0351b85daf87ff8afea07fc8582ce7f865f4adcae45cf7bf625'
BANK_INPUT = dict(name='natural-bank.zip', bytes=2803293,
    sha256='173987dba2cc71f5bde849dc07b06d7b3b6d14143f4cb4737c02d4672d6d63e5')
IMPLEMENTATION_NAMES = {'proposal_types.py', 'proposal_sites.py', 'proposal_constraints.py',
    'proposal_numerics.py', 'proposal_training.py', 'proposal_adam_reference.py',
    'proposal_qualify_loss.py', 'proposal_constraint_fixture.py', 'qualify_proposal_constraints.py',
    'CONSTRAINT_QUALIFICATION_PROTOCOL.json', 'NUMERICAL_QUALIFICATION_PROTOCOL.json',
    'IMPLEMENTATION_SPEC.json', 'IMPLEMENTATION_INTERFACE_ZH.md'}
PROPOSAL_NAMES = IMPLEMENTATION_NAMES | {'IMPLEMENTATION_SOURCE_MANIFEST.json',
                                        'proposal_worker.py', 'proposal_store.py', 'PROTOCOL_DRAFT.json'}
ADAPTER_NAMES = {'zip_volumes.py', 'bank_archive.py', 'cloud_contract.py',
                 'identity_retention.py', 'proposal_binding.py', 'cloud_runner.py'}


def byte_identity(value, cap=262144):
    need(type(value) is dict and set(value) == {'bytes', 'sha256'}
         and type(value['bytes']) is int and 0 < value['bytes'] <= cap
         and digest(value['sha256']), 'Exact bounded byte identity')


def configuration(raw, expected_reader_sha):
    config = parse(raw)
    keys = {'schema', 'owning_task', 'mode', 'arm', 'cooperative_seconds',
        'resource_profile', 'resource_contract_sha256', 'input_manifest_sha256', 'bank_input',
        'core_manifest_sha256', 'environment', 'expected_initial_sha256', 'expected_base_sha256',
        'proposal_source_manifest_sha256', 'proposal_protocol_sha256', 'numerical_protocol_sha256',
        'independent_reader_manifest_sha256', 'loss_qualification_input'}
    need(type(config) is dict and set(config) == keys and canonical(config) == raw,
         'Exact canonical new execution configuration')
    fixed = dict(schema='natural-proposal-private600-execution-v1', arm='phase_trainable',
        cooperative_seconds=576, resource_profile=PROFILE, resource_contract_sha256=CONTRACT_SHA,
        bank_input=BANK_INPUT, expected_initial_sha256=INITIAL_SHA, expected_base_sha256=BASE_SHA,
        proposal_protocol_sha256=PARENT_SHA, numerical_protocol_sha256=NUMERIC_SHA,
        independent_reader_manifest_sha256=expected_reader_sha)
    for key, wanted in fixed.items():
        same(config[key], wanted, 'Frozen new execution binding: '+key)
    need(config['mode'] in ('qualify-only', 'capability-train')
         and type(config['owning_task']) is str and 0 < len(config['owning_task']) <= 256
         and all(digest(config[k]) for k in ('input_manifest_sha256', 'core_manifest_sha256',
                 'proposal_source_manifest_sha256', 'independent_reader_manifest_sha256')),
         'Explicit proposal mode, owner and source pins')
    need(sha(canonical(config['environment'])) == ENV_SHA, 'Unchanged actual qualified environment identity')
    loss = config['loss_qualification_input']
    if config['mode'] == 'qualify-only':
        need(loss is None, 'Qualification has no prior loss receipt input')
    else:
        need(type(loss) is dict and set(loss) == {'name', 'bytes', 'sha256'}
             and loss['name'] == 'loss-qualification.json', 'Explicit training qualification input')
        byte_identity({key:loss[key] for key in ('bytes', 'sha256')}, 16384)
    return config


def embedded_entry(raw, config, bodies, declared_size):
    constants = {}
    for node in ast.walk(ast.parse(raw)):
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            name = node.targets[0].id
            if name in ('BLOB', 'BLOB_SHA'):
                need(name not in constants, 'Unique fixed source envelope constants')
                constants[name] = ast.literal_eval(node.value)
    need(set(constants) == {'BLOB', 'BLOB_SHA'} and all(type(x) is str for x in constants.values()),
         'Exact literal embedded envelope and digest')
    compressed = base64.b64decode(constants['BLOB'], validate=True)
    need(sha(compressed) == constants['BLOB_SHA'], 'Original compressed source envelope SHA')
    reader = zlib.decompressobj()
    unpacked = reader.decompress(compressed, 524289)
    need(0 < len(unpacked) <= 524288 and reader.eof
         and not reader.unused_data and not reader.unconsumed_tail, 'Bounded complete source envelope')
    payload = parse(unpacked)
    need(set(payload) == {'schema', 'files', 'config'}
         and payload['schema'] == 'natural-proposal-private600-source-payload-v1'
         and canonical(payload) == unpacked and len(unpacked) == declared_size,
         'Complete canonical new source envelope and recorded size')
    same(payload['config'], config, 'Actual embedded configuration equals external frozen configuration')
    need(type(payload['files']) is dict and set(payload['files']) == set(bodies),
         'Every retained source is present once in the actual entry envelope')
    for name, body in bodies.items():
        same(payload['files'][name], dict(bytes=len(body), sha256=sha(body), text=body.decode('utf-8')),
             'Every embedded source word equals retained/frozen source bytes')
    return dict(compressed_sha256=sha(compressed), envelope_bytes=len(unpacked),
                embedded_files=len(bodies), entry_instructions_not_executed=True)


def bind_sources(bundle, config_raw, build_raw, expected_build_sha, expected_reader_sha):
    need(digest(expected_build_sha) and sha(build_raw) == expected_build_sha,
         'Externally frozen complete source build receipt')
    config, build = configuration(config_raw, expected_reader_sha), parse(build_raw)
    keys = {'schema', 'entry', 'core_snapshot_sha256', 'core_manifest_sha256',
        'proposal_source_manifest_sha256', 'numerical_protocol_sha256',
        'independent_reader_manifest_sha256', 'source_files', 'source_bytes', 'source_envelope_bytes',
        'sources', 'config_sha256', 'private_input_manifest_sha256', 'mode', 'scientific_worker',
        'original_actual_generator_source_unchanged', 'original_scientific_worker_unchanged',
        'environment_qualification', 'loss_qualification_input',
        'environment_qualification_executed_by_builder', 'bank_payload_read',
        'scientific_code_executed', 'remote_write', 'process_request_created', 'execution_authorized'}
    need(type(build) is dict and set(build) == keys, 'Exact new build receipt schema')
    expected = dict(schema='natural-proposal-private600-source-build-v1', core_snapshot_sha256=CORE_SHA,
        core_manifest_sha256=config['core_manifest_sha256'],
        proposal_source_manifest_sha256=config['proposal_source_manifest_sha256'],
        numerical_protocol_sha256=NUMERIC_SHA, independent_reader_manifest_sha256=expected_reader_sha,
        config_sha256=sha(config_raw), private_input_manifest_sha256=config['input_manifest_sha256'],
        mode=config['mode'], scientific_worker='proposal_worker.run',
        original_actual_generator_source_unchanged=True, original_scientific_worker_unchanged=False,
        environment_qualification=config['environment']['qualification'],
        loss_qualification_input=config['loss_qualification_input'],
        environment_qualification_executed_by_builder=False, bank_payload_read=False,
        scientific_code_executed=False, remote_write=False, process_request_created=False,
        execution_authorized=False)
    for key, value in expected.items():
        same(build[key], value, 'Frozen build/config identity and scope')
    sources = build['sources']
    need(type(sources) is dict and 1 <= len(sources) <= 48
         and type(build['source_files']) is int and build['source_files'] == len(sources)
         and type(build['source_bytes']) is int
         and build['source_bytes'] == sum(row['bytes'] for row in sources.values()) <= 524288
         and type(build['source_envelope_bytes']) is int,
         'Exact bounded source-only build count/bytes')
    same(bundle.json('evidence/execution_binding.json', 65536), config, 'Retained complete execution binding')
    same(bundle.json('evidence/source_identities.json', 65536), sources, 'All retained source identities')
    bodies = {}
    for name, item in sources.items():
        relative(name)
        byte_identity(item)
        raw = bundle.read('evidence/source/'+name, 262144)
        same(dict(bytes=len(raw), sha256=sha(raw)), item, 'Every retained original source byte')
        bodies[name] = raw
    entry = bundle.read('evidence/source/ENTRY.py', 262144)
    byte_identity(build['entry'])
    same(dict(bytes=len(entry), sha256=sha(entry)), build['entry'], 'Externally frozen actual entry bytes')
    snapshot_raw = bodies['adapter/CORE_SOURCE_SNAPSHOT.json']
    need(sha(snapshot_raw) == CORE_SHA, 'Original unchanged 21 scientific sources')
    snapshot = parse(snapshot_raw)
    need(snapshot['files_count'] == len(snapshot['files']) == 21 and snapshot['bytes'] == 182756
         and all(sources.get('core/'+name) == item for name, item in snapshot['files'].items()),
         'All original core source names/bytes')
    core_raw, core = bodies['core/SOURCE_MANIFEST.json'], parse(bodies['core/SOURCE_MANIFEST.json'])
    need(sha(core_raw) == config['core_manifest_sha256'], 'Generated original-core manifest identity')
    same(core, dict(schema='natural-phase-source-closure-v1',
        environment={k:config['environment'][k] for k in ('python', 'packages')}, files=snapshot['files']),
         'Exact core closure and unchanged package environment')
    manifest_raw = bodies['proposal/PROPOSAL_SOURCE_MANIFEST.json']
    need(sha(manifest_raw) == config['proposal_source_manifest_sha256'], 'Frozen complete new proposal source closure')
    manifest = parse(manifest_raw)
    same(set(manifest), {'schema', 'files', 'core_snapshot_sha256', 'protocol_sha256',
        'numerical_protocol_sha256', 'implementation_spec_sha256', 'implementation_manifest_sha256'},
        'Proposal source manifest fields')
    expected = dict(schema='natural-proposal-source-closure-v1', core_snapshot_sha256=CORE_SHA,
        protocol_sha256=PARENT_SHA, numerical_protocol_sha256=NUMERIC_SHA,
        implementation_spec_sha256=SPEC_SHA, implementation_manifest_sha256=IMPLEMENTATION_SHA)
    for key, value in expected.items():
        same(manifest[key], value, 'Frozen new implementation/protocol identity')
    need(set(manifest['files']) == PROPOSAL_NAMES, 'Exact new scientific source namespace')
    for name, item in manifest['files'].items():
        same(sources['proposal/'+name], item, 'Every new scientific source belongs to the sealed closure')
    implementation_raw = bodies['proposal/IMPLEMENTATION_SOURCE_MANIFEST.json']
    need(sha(implementation_raw) == IMPLEMENTATION_SHA, 'Exact reviewed thirteen-file implementation manifest')
    implementation = parse(implementation_raw)
    need(implementation['schema'] == 'natural-finite-proposal-implementation-source-v1'
         and implementation['old_draft_sha256'] == PARENT_SHA
         and set(implementation['files']) == IMPLEMENTATION_NAMES
         and all(implementation['files'][name] == manifest['files'][name] for name in IMPLEMENTATION_NAMES),
         'Every reviewed implementation byte retained')
    for name, expected_sha in (('PROTOCOL_DRAFT.json', PARENT_SHA),
            ('NUMERICAL_QUALIFICATION_PROTOCOL.json', NUMERIC_SHA), ('IMPLEMENTATION_SPEC.json', SPEC_SHA)):
        need(sha(bodies['proposal/'+name]) == expected_sha, 'Exact prospective protocol/specification bytes')
    wanted = {'core/'+name for name in snapshot['files']} | {'core/SOURCE_MANIFEST.json',
        'adapter/CORE_SOURCE_SNAPSHOT.json', 'proposal/PROPOSAL_SOURCE_MANIFEST.json'}
    wanted |= {'proposal/'+name for name in PROPOSAL_NAMES} | {'adapter/'+name for name in ADAPTER_NAMES}
    need(set(sources) == wanted, 'No additional/omitted source in new full build')
    envelope = embedded_entry(entry, config, bodies, build['source_envelope_bytes'])
    return config, dict(source_files=len(sources), original_core_files=21, original_core_bytes=182756,
        configuration_sha256=sha(config_raw), build_receipt_sha256=expected_build_sha,
        producer_manifest_sha256=config['proposal_source_manifest_sha256'],
        entry_sha256=build['entry']['sha256'], core_snapshot_sha256=CORE_SHA,
        implementation_manifest_sha256=IMPLEMENTATION_SHA, numerical_protocol_sha256=NUMERIC_SHA,
        all_retained_source_bytes_checked=True, embedded_source=envelope,
        actual_executed_instruction_stream_independently_replayed=False)
