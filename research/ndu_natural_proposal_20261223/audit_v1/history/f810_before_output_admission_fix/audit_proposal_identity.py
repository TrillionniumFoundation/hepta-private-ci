"""Complete recorded source, private-input and actual-import identity proof."""
from audit_bundle import canonical, digest, need, sha
from audit_proposal_admission import BANK_MANIFEST, inputs
from audit_proposal_bindings import ENV_SHA
from audit_proposal_numeric import same

BANK_IDENTITY = 'ae5eff9d3f0be8ec807b51943249938aaedfa6fce66a9c6dd457efb808bfdc3b'
BANK_RESULT = 'bc52939f7ee6257b274f58c6ac0300210ba2883e06c85ce6b6a440b7c610b7c3'


def environment(value, expected, qualified):
    common = {'python', 'packages', 'actual_module_versions', 'module_entry_identities'}
    keys = common | ({'qualification', 'whole_dependency_package_identity_claimed'} if qualified else
        {'entire_dependency_package_rehash_claimed', 'torch_version', 'torch_num_threads',
         'torch_num_interop_threads', 'foundation_encoder_loaded'})
    need(type(value) is dict and set(value) == keys and type(value['python']) is str
         and value['python'].split()[0] == expected['python'], 'Actual recorded import environment schema')
    for key in ('packages', 'module_entry_identities'):
        same(value[key], expected[key], 'Actual imported module version/entry identity')
    same(value['actual_module_versions'], expected['packages'], 'Module versions equal package metadata')
    if qualified:
        same(value['qualification'], expected['qualification'], 'Completed independent Torch qualification')
        need(value['whole_dependency_package_identity_claimed'] is False, 'Module-entry scope only')
    else:
        same(value['torch_version'], '2.14.1+cpu', 'Qualified CPU Torch version')
        for key in ('torch_num_threads', 'torch_num_interop_threads'):
            same(value[key], 1, 'Original single-thread scientific bootstrap')
        need(value['foundation_encoder_loaded'] is False
             and value['entire_dependency_package_rehash_claimed'] is False, 'Scientific import scope')


def observed_names(details, sources, bank_names=None):
    keys = {'source_names_seen', 'source_second_names_seen'}
    if bank_names is not None:
        keys |= {'bank_names_seen', 'bank_second_names_seen'}
    need(type(details) is dict and set(details) == keys, 'Complete identity-enumeration observations')
    for field, names in (('source_names_seen', sources), ('source_second_names_seen', sources),
                          ('bank_names_seen', bank_names), ('bank_second_names_seen', bank_names)):
        if names is None:
            continue
        value = details[field]
        need(type(value) is list and all(type(x) is str for x in value)
             and sorted(value) == sorted(names), 'Exact complete original namespace observations')


def verify_identity(bundle, config, binding):
    expected = config['environment']
    need(sha(canonical(expected)) == ENV_SHA, 'Exact actual qualified environment')
    sources = bundle.json('evidence/source_identities.json', 65536)
    proof = bundle.json('identity_checks.json', 262144)
    keys = {'schema', 'status', 'before_complete', 'after_complete', 'before', 'after',
        'before_details', 'after_details', 'admission_observations', 'before_sha256', 'after_sha256', 'verified'}
    need(type(proof) is dict and set(proof) == keys
         and proof['schema'] == 'natural-proposal-private600-identity-proof-v1'
         and proof['status'] == 'passed' and proof['before_complete'] is True and proof['after_complete'] is True,
         'Complete successful new before/after proof')
    before, after = proof['before'], proof['after']
    fields = {'source_files', 'bank_files', 'entry_source', 'core_manifest_sha256', 'environment',
              'private_inputs', 'proposal_source_manifest_sha256'}
    need(type(before) is dict and set(before) == fields, 'All source/bank/private-input identity fields')
    same(after, before, 'Every actual before/after identity word unchanged')
    need(proof['before_sha256'] == proof['after_sha256'] == sha(canonical(before)), 'Full canonical identity proof')
    same(before['source_files'], sources, 'Bound sources agree with identity snapshots')
    same(before['entry_source'], {k:bundle.files['evidence/source/ENTRY.py'][k] for k in ('bytes', 'sha256')},
         'Exact entry source before/after identity')
    need(before['entry_source']['sha256'] == binding['entry_sha256']
         and before['core_manifest_sha256'] == config['core_manifest_sha256']
         and before['proposal_source_manifest_sha256'] == config['proposal_source_manifest_sha256'],
         'Original core and new source closure identities')
    wanted_inputs = {row['name']:{k:row[k] for k in ('bytes', 'sha256')} for row in inputs(config)}
    same(before['private_inputs'], wanted_inputs, 'All bank/qualification input bytes checked twice')
    originals = before['bank_files']
    need(type(originals) is dict and len(originals) == 295
         and sum(row['bytes'] for row in originals.values()) == 2766359
         and sha(canonical(originals)) == BANK_IDENTITY
         and originals['BANK_MANIFEST.json']['sha256'] == BANK_MANIFEST
         and originals['result.json']['sha256'] == BANK_RESULT, 'All 295 original bank file identities')
    for name, item in originals.items():
        need(type(name) is str and not name.startswith('/') and '\\' not in name
             and all(part not in ('', '.', '..') for part in name.split('/'))
             and type(item) is dict and set(item) == {'name', 'bytes', 'sha256'}
             and item['name'] == name and type(item['bytes']) is int and 0 <= item['bytes'] <= 262144
             and digest(item['sha256']), 'Every bounded original bank descriptor')
    for label in ('before', 'after'):
        observed_names(proof[label+'_details'], sources, originals)
    admission = proof['admission_observations']
    need(type(admission) is dict and set(admission) == {'files', 'details'}, 'Initial admission observation')
    same(admission['files'], sources, 'Complete pre-science source admission')
    observed_names(admission['details'], sources)
    expected_verified = dict(source_files=len(sources), bank_files=295, bank_bytes=2766359,
        bank_identity_sha256=BANK_IDENTITY, before_sha256=proof['before_sha256'],
        after_sha256=proof['after_sha256'], entry_source_sha256=binding['entry_sha256'])
    same(proof['verified'], expected_verified, 'Complete identity proof result')
    same(bundle.json('identity_before.json', 262144),
         dict(snapshot=before, details=proof['before_details'], sha256=proof['before_sha256']),
         'Separately retained exact pre-science identity record')
    environment(before['environment'], expected, True)
    imported = bundle.json('environment.json', 65536)
    need(type(imported) is dict and set(imported) == {'qualified', 'scientific'}, 'Two actual import records')
    same(imported['qualified'], before['environment'], 'Imported environment and pre-science observation')
    environment(imported['scientific'], expected, False)
    bank_admission = bundle.json('evidence/full_bank_hash_admission.json', 65536)
    same(bank_admission, dict(files=295, original_bytes=2766359, bank_manifest_sha256=BANK_MANIFEST,
        original_result_sha256=BANK_RESULT, transport=config['bank_input'],
        all_original_file_bytes_verified=True, semantic_target_or_vector_decodes=0),
        'Complete hash-only bank transport admission')
    return dict(passed=True, whole_bank_files=295, whole_bank_bytes=2766359,
        whole_bank_identity_sha256=BANK_IDENTITY, qualified_environment_sha256=ENV_SHA,
        identity_proof_sha256=bundle.files['identity_checks.json']['sha256'],
        before_after_identities_equal=True, source_files=len(sources), private_input_files=len(wanted_inputs),
        actual_environment_and_kernel_resources_independently_replayed=False)
