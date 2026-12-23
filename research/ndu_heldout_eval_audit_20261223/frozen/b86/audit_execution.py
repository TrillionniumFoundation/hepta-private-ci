"""Bind saved actual environment, whole-bank and before/after source records."""
from audit_bundle import canonical, digest, need, sha

BANK_IDENTITY = 'ae5eff9d3f0be8ec807b51943249938aaedfa6fce66a9c6dd457efb808bfdc3b'
BANK_MANIFEST = 'c7fab5b1b86aef45aa2cadd047f01e097899abeaa6365f806007fc6fb88898fc'
BANK_RESULT = 'bc52939f7ee6257b274f58c6ac0300210ba2883e06c85ce6b6a440b7c610b7c3'
PROFILE = 'private-ml-cpu600-as16g-art96m-v1'
CONTRACT = '5262a4deef15c0351b85daf87ff8afea07fc8582ce7f865f4adcae45cf7bf625'


def bank_descriptor(name, item):
    need(type(name) is str and name.isascii() and len(name) <= 192
         and not name.startswith('/') and '\\' not in name and '\x00' not in name
         and all(part not in ('', '.', '..') for part in name.split('/'))
         and type(item) is dict and set(item) == {'name','bytes','sha256'}
         and item['name'] == name and type(item['bytes']) is int
         and 0 <= item['bytes'] <= 262144 and digest(item['sha256']),
         'Exact bounded original bank descriptor')
    return True


def environment(value, expected, qualified):
    need(type(value) is dict and value['python'].split()[0] == expected['python']
         and value['packages'] == value['actual_module_versions'] == expected['packages']
         and value['module_entry_identities'] == expected['module_entry_identities'],
         'Actual imported Python, package versions and module-entry identities')
    if qualified:
        need(value['qualification'] == expected['qualification']
             and value['whole_dependency_package_identity_claimed'] is False,
             'Actual imports linked to completed independent Torch qualification')
    else:
        need(value['torch_version'] == '2.14.1+cpu'
             and type(value['torch_num_threads']) is int and value['torch_num_threads'] == 1
             and type(value['torch_num_interop_threads']) is int and value['torch_num_interop_threads'] == 1
             and value['foundation_encoder_loaded'] is False
             and value['entire_dependency_package_rehash_claimed'] is False,
             'Recorded CPU scientific bootstrap thread/encoder scope')


def verify_execution(bundle, config, report, source_binding):
    expected = config['environment']
    need(set(expected) == {'python','packages','module_entry_identities','qualification'}
         and expected['python'] == '3.13.18'
         and expected['packages'] == dict(torch='2.14.1+cpu',numpy='2.4.6',scipy='1.16.3',mpmath='1.3.0')
         and set(expected['module_entry_identities']) == set(expected['packages'])
         and expected['qualification']['passed'] is True
         and digest(expected['qualification']['artifact_sha256'])
         and digest(expected['qualification']['audit_sha256']), 'Exact qualified environment contract')
    for item in expected['module_entry_identities'].values():
        need(set(item) == {'bytes','sha256'} and type(item['bytes']) is int
             and 0 < item['bytes'] <= 1048576 and digest(item['sha256']), 'Module entry byte identity')
    need(config['resource_profile'] == PROFILE and config['resource_contract_sha256'] == CONTRACT
         and config['cooperative_seconds'] == 576, 'Versioned private600 execution profile')
    sources = bundle.json('evidence/source_identities.json', 65536)
    proof = bundle.json('identity_checks.json', 262144)
    need(proof['schema'] == 'natural-private600-identity-proof-v2'
         and proof['status'] == 'passed' and proof['before_complete'] is True
         and proof['after_complete'] is True, 'Complete before and after identity records')
    before, after = proof['before'], proof['after']
    fields = {'source_files','bank_files','entry_source','core_manifest_sha256','environment'}
    need(set(before) == fields and set(after) == fields and before == after
         and proof['before_sha256'] == sha(canonical(before))
         and proof['after_sha256'] == sha(canonical(after)), 'Every before/after identity word is unchanged')
    need(before['source_files'] == sources and before['core_manifest_sha256'] == config['core_manifest_sha256']
         and before['entry_source'] == {key:bundle.files['evidence/source/ENTRY.py'][key]
                                       for key in ('bytes','sha256')}
         and before['entry_source']['sha256'] == source_binding['entry_sha256'],
         'Identity snapshots match independently bound retained source and entry bytes')
    originals = before['bank_files']
    need(type(originals) is dict and len(originals) == 295
         and all(bank_descriptor(name, item) for name,item in originals.items())
         and sum(item['bytes'] for item in originals.values()) == 2766359
         and sha(canonical(originals)) == BANK_IDENTITY
         and originals['BANK_MANIFEST.json']['sha256'] == BANK_MANIFEST
         and originals['result.json']['sha256'] == BANK_RESULT, 'Complete original bank identity')
    environment(before['environment'], expected, True)
    before_saved = bundle.json('identity_before.json', 262144)
    need(set(before_saved) == {'snapshot','details','sha256'}
         and before_saved['snapshot'] == before and before_saved['details'] == proof['before_details']
         and before_saved['sha256'] == proof['before_sha256']
         and proof['admission_observations']['files'] == sources,
         'Separately retained pre-science snapshot and initial source admission')
    expected_verified = dict(source_files=len(sources),bank_files=295,bank_bytes=2766359,
        bank_identity_sha256=BANK_IDENTITY,before_sha256=proof['before_sha256'],
        after_sha256=proof['after_sha256'],entry_source_sha256=source_binding['entry_sha256'])
    need(proof['verified'] == expected_verified, 'Original postcheck result agrees with full independently read identities')
    imported = bundle.json('environment.json', 65536)
    need(set(imported) == {'qualified','scientific'}
         and imported['qualified'] == before['environment'], 'Actual import record and snapshot consistency')
    environment(imported['qualified'], expected, True)
    environment(imported['scientific'], expected, False)
    admission = bundle.json('evidence/full_bank_hash_admission.json', 65536)
    need(admission['files'] == 295 and admission['original_bytes'] == 2766359
         and admission['bank_manifest_sha256'] == BANK_MANIFEST
         and admission['original_result_sha256'] == BANK_RESULT
         and admission['transport'] == config['bank_input']
         and admission['all_original_file_bytes_verified'] is True
         and type(admission['semantic_target_or_vector_decodes']) is int
         and admission['semantic_target_or_vector_decodes'] == 0,
         'Original hash-only bank transport admission record')
    need(report['schema'] == 'natural-phase-private-worker-v2'
         and report['mode'] == config['mode'] and report['arm'] == config['arm']
         and report['source_manifest_sha256'] == config['core_manifest_sha256']
         and report['qualification'] == expected['qualification']
         and report['foundation_encoder_loaded'] is False
         and type(report['encoder_forward_calls']) is int and report['encoder_forward_calls'] == 0
         and report['population_improvement_claimed'] is False and report['deployment_accepted'] is False
         and report['original_scientific_run_function_unchanged'] is True
         and report['original_store_source_and_scientific_worker_unchanged'] is True
         and report['private_scientific_outputs'] is True and report['raw_cap_bytes'] == 95944704
         and report['zip_header_reserve_bytes'] == 2097152
         and report['transport_profile'] == 'private600-stream-v2', 'Complete scientific report and scope')
    resource = report['resources']
    need(resource['profile'] == PROFILE and resource['contract_sha256'] == CONTRACT
         and resource['source_sha256'] == source_binding['entry_sha256']
         and resource['cgroup_enforced'] is False
         and resource['aggregate_memory_or_CPU_quota_claimed'] is False
         and resource['storage_reservation_claimed'] is False
         and resource['before_input_attestation_verified'] is True
         and resource['after_input_attestation_check_pending'] is True,
         'Original process-resource record and outer attestation boundary')
    maxima = dict(CPU=[550,560],AS=[17179869184,17179869184],FSIZE=[4194304,4194304],
                  NOFILE=[64,64],CORE=[0,0])
    need(set(resource['actual_rlimits']) == set(maxima), 'Five bounded resource-limit pairs')
    for name,cap in maxima.items():
        values = resource['actual_rlimits'][name]
        need(type(values) is list and len(values) == 2
             and all(type(v) is int and 0 <= v <= limit for v,limit in zip(values,cap)),
             'Recorded actual limit does not exceed the fixed profile')
    need(type(resource['affinity']) is list and len(resource['affinity']) == 1
         and type(resource['affinity'][0]) is int and type(resource['nice']) is int and resource['nice'] >= 15
         and type(resource['observed_free_storage_bytes']) is int
         and resource['observed_free_storage_bytes'] >= 1073741824, 'Recorded process affinity/nice/storage')
    return dict(passed=True, whole_bank_files=295, whole_bank_bytes=2766359,
        whole_bank_identity_sha256=BANK_IDENTITY,
        identity_proof_sha256=bundle.files['identity_checks.json']['sha256'],
        before_snapshot_sha256=proof['before_sha256'], after_snapshot_sha256=proof['after_sha256'],
        qualified_environment=expected, before_after_identities_equal=True,
        actual_environment_and_kernel_resources_independently_replayed=False,
        outer_native_after_attestation_and_precollect_gate_required=True)
