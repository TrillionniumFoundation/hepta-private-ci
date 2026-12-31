"""Eight new real-metadata groups; old mock/model suites are not called."""
import ast
import json
from control_common import bounded, encoded, identity


def set_protocol(source, update):
    path = source / 'SCIENTIFIC_PROTOCOL.json'
    value = json.loads(bounded(path))
    update(value)
    path.write_bytes(encoded(value))


def append_metadata(source, name):
    path = source / name
    with path.open('ab') as stream:
        stream.write(b'\n')


def typed_lineage_positive(c):
    c.lineage('actual_frozen_lineage_and_policy')


def compatibility_field_values_and_types(c):
    cases = [
        ('policy_bool_as_integer', lambda p: p['loader_compatibility'].__setitem__('only_key_renaming', 1),
         'lineage_loader_policy_exact_type_and_value'),
        ('policy_integer_as_float', lambda p: p['loader_compatibility'].__setitem__('tensor_count_cap', 256.0),
         'lineage_loader_policy_exact_type_and_value'),
        ('policy_unknown_key', lambda p: p['loader_compatibility'].__setitem__('unreviewed_option', False),
         'lineage_loader_policy_exact_type_and_value'),
        ('prior_source_changed', lambda p: p.__setitem__('prior_failed_source_sha256', '0' * 64),
         'lineage_prior_failed_source_exact'),
        ('prior_source_wrong_type', lambda p: p.__setitem__('prior_failed_source_sha256', 84),
         'lineage_prior_failed_source_exact'),
        ('unchanged_flag_integer_zero', lambda p: p.__setitem__('scientific_thresholds_algorithm_and_caps_changed', 0),
         'lineage_scientific_change_flag_must_be_false'),
        ('unchanged_flag_true', lambda p: p.__setitem__('scientific_thresholds_algorithm_and_caps_changed', True),
         'lineage_scientific_change_flag_must_be_false')]
    for label, mutation, error in cases:
        c.lineage(label, mutation, error)


def exact_added_field_roster(c):
    for field in ('loader_compatibility', 'prior_failed_source_sha256',
                  'scientific_thresholds_algorithm_and_caps_changed'):
        c.lineage('missing_' + field, lambda p, field=field: p.pop(field),
                  'lineage_compatibility_fields_missing')
    cases = [
        ('unknown_top_level', lambda p: p.__setitem__('unreviewed_top_level', None),
         'lineage_protocol_exact_additions'),
        ('missing_old_lineage', lambda p: p.pop('execution_lineage'),
         'lineage_existing_execution_exact'),
        ('missing_old_assets', lambda p: p.pop('model_load_assets_manifest_sha256'),
         'lineage_existing_model_assets_exact'),
        ('lineage_nested_unknown', lambda p: p['execution_lineage'].__setitem__('extra', 0),
         'lineage_existing_execution_exact'),
        ('lineage_bytes_float', lambda p: p['execution_lineage']['preflight_report'].__setitem__('bytes', 15275.0),
         'lineage_existing_execution_exact'),
        ('old_assets_hash_changed', lambda p: p.__setitem__('model_load_assets_manifest_sha256', '0' * 64),
         'lineage_existing_model_assets_exact'),
        ('old_assets_type_changed', lambda p: p.__setitem__('model_load_assets_manifest_sha256', 954),
         'lineage_existing_model_assets_exact')]
    for label, mutation, error in cases:
        c.lineage(label, mutation, error)


def original_scientific_fields(c):
    cases = [
        ('original_margin_changed', lambda p: p.__setitem__('construct_margin', '1.0003'),
         'lineage_original_scientific_field_changed'),
        ('original_candidate_count_float', lambda p: p.__setitem__('candidate_count', 1.0),
         'lineage_original_scientific_field_changed'),
        ('original_autograd_bool', lambda p: p.__setitem__('autograd_calls', False),
         'lineage_original_scientific_field_changed'),
        ('original_cache_integer', lambda p: p.__setitem__('use_cache', 0),
         'lineage_original_scientific_field_changed'),
        ('original_none_field_missing', lambda p: p.pop('radius_constraint'),
         'lineage_protocol_exact_additions')]
    for label, mutation, error in cases:
        c.lineage(label, mutation, error)


def real_perform_prefix_positive(c):
    late_binding_wiring(c)
    c.perform('actual_real_prefix')


def late_binding_wiring(c):
    raw = bounded(c.source / 'science/run_greedy_replay.py')
    function = next(n for n in ast.parse(raw).body
                    if isinstance(n, ast.FunctionDef) and n.name == 'perform')
    assignments = [n for n in ast.walk(function) if isinstance(n, ast.Assign)
                   and any(isinstance(t, ast.Name) and t.id == 'bound_modules' for t in n.targets)]
    c.fixture_counts['static_binding_wiring_checks'] += 1
    row = {'kind': 'static_late_binding_wiring', 'runner_identity': identity(raw),
           'scope': 'AST wiring only, no numeric module import or successful model claim'}
    c.cases.append(row)
    c.check(len(assignments) == 1 and isinstance(assignments[0].value, ast.List)
            and [(n.elts[0].id, n.elts[1].value) for n in assignments[0].value.elts] == [
                ('greedy_io', 'greedy_io.py'), ('prepare_public_inputs', 'prepare_public_inputs.py'),
                ('greedy_lineage', 'greedy_lineage.py'), ('greedy_loader_compat', 'greedy_loader_compat.py')],
            'early four module identities retained')
    index = next(i for i,n in enumerate(function.body) if isinstance(n, ast.Import)
                 and [a.name for a in n.names] == ['greedy_core'])
    expected = ast.parse('bound_modules.append((greedy_core, "greedy_core.py"))\n'
        'module_before.update(source_module_bindings(Path(__file__).parent, [(greedy_core, "greedy_core.py")]))').body
    c.check([ast.dump(n, include_attributes=False) for n in function.body[index+1:index+3]] ==
            [ast.dump(n, include_attributes=False) for n in expected],
            'late core appended to final list then only its identity added')
    comparison = ast.parse('module_before == source_module_bindings(Path(__file__).parent, bound_modules)', mode='eval').body
    c.check(sum(ast.dump(n, include_attributes=False) == ast.dump(comparison, include_attributes=False)
                for n in ast.walk(function)) == 1,
            'final comparison reuses complete same binding list')
    c.check(identity(bounded(c.source / 'science/greedy_core.py')) == {
        'bytes': 9209, 'sha256': '9949f35f41c309e5b442b449dbd05e2fa3396099950efa28cdcae44490426a73'},
        'numeric core exact original bytes')
    row['static_wiring_passed'] = True


def real_perform_source_and_protocol_gates(c):
    c.perform('changed_core_bytes',
        lambda source, cache: append_metadata(source, 'science/greedy_core.py'),
        'roster_file_identity_mismatch')
    c.perform('protocol_hash_mismatch', expected='bound_file_sha256_mismatch',
              protocol_sha_override='0' * 64)
    c.perform('protocol_source_binding',
        lambda source, cache: set_protocol(source, lambda p: p.__setitem__('source_manifest_sha256', '0' * 64)),
        'protocol_source_or_model_identity')
    c.perform('protocol_model_revision',
        lambda source, cache: set_protocol(source, lambda p: p.__setitem__('model_revision', '0' * 40)),
        'protocol_source_or_model_identity')


def real_perform_prepared_asset_gates(c):
    for label, path in [('inputs_hash_mismatch', 'prepared/INPUTS.json'),
                        ('software_hash_mismatch', 'prepared/SOFTWARE_LOCK.json'),
                        ('original_assets_hash_mismatch', 'prepared/ORIGINAL_ASSETS_MANIFEST.json')]:
        c.perform(label, lambda source, cache, path=path: append_metadata(source, path),
                  'bound_file_sha256_mismatch')
    c.perform('actual_lineage_policy_type_gate',
        lambda source, cache: set_protocol(source,
            lambda p: p['loader_compatibility'].__setitem__('only_key_renaming', 1)),
        'lineage_loader_policy_exact_type_and_value')


def config_roster_and_real_input_validation(c):
    c.perform('model_assets_hash_mismatch',
        lambda source, cache: append_metadata(source, 'MODEL_LOAD_ASSETS.json'),
        'bound_file_sha256_mismatch')
    c.perform('cached_config_hash_mismatch',
        lambda source, cache: append_metadata(cache, 'config.json'),
        'roster_file_identity_mismatch')
    c.validate('target_sequence_length',
        mutate_inputs=lambda x: x['targets'][0].__setitem__('K', x['targets'][0]['K'] + 1),
        expected='input_target_sequence_contract')
    c.validate('protected_target_prefix_overlap',
        mutate_inputs=lambda x: x['protected_prefixes'][0].__setitem__('input_ids', x['target_prefixes'][0]['input_ids']),
        expected='input_prefix_overlap')
    c.validate('processed_position_cap_binding',
        mutate_protocol=lambda p: p.__setitem__('max_processed_token_positions', 901),
        expected='input_count_cap_or_edited_ids_binding')


GROUPS = [
    ('typed_lineage_positive', typed_lineage_positive),
    ('compatibility_field_values_and_types', compatibility_field_values_and_types),
    ('exact_added_field_roster', exact_added_field_roster),
    ('original_scientific_fields', original_scientific_fields),
    ('real_perform_prefix_positive', real_perform_prefix_positive),
    ('real_perform_source_and_protocol_gates', real_perform_source_and_protocol_gates),
    ('real_perform_prepared_asset_gates', real_perform_prepared_asset_gates),
    ('config_roster_and_real_input_validation', config_roster_and_real_input_validation)]

