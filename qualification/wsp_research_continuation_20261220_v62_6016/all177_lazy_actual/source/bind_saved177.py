"""Whole-byte and producer-provenance binding, without value arithmetic."""
import gzip
import io
import json

LAWS = ('independent', 'learned')

def need(ok, message):
    if not ok:
        raise ValueError(message)

def identity(item):
    return {k: item[k] for k in ('bytes', 'sha256')}

def bad_constant(value):
    raise ValueError('nonfinite JSON constant: ' + value)

def decode(raw):
    return json.loads(raw, parse_constant=bad_constant)

def compressed_json(raw, cap):
    with gzip.GzipFile(fileobj=io.BytesIO(raw), mode='rb') as stream:
        data = stream.read(cap + 1)
        need(len(data) <= cap and not stream.read(1), 'bounded whole gzip decoding')
    return decode(data), len(data)

def parent_pass(obj):
    need(obj['success'] is True and obj['scientific_completed'] is True
         and obj['collection_complete'] is True and obj['child_exit_code'] == 0
         and not obj['timeout'] and not obj['errors'], 'original complete parent terminal')

def bind(protocol, read_bound):
    """Hash every frozen file before returning any scientific compressed input."""
    p = protocol['provenance']
    objects = {role: decode(read_bound(item)) for role, item in p.items()
               if role != 'original_core_source'}
    read_bound(p['original_core_source'])
    audit = objects['byte_audit']
    need(audit['status'] == 'ALL_REQUIRED_ORIGINAL_BYTES_LOCATED_AND_BOUND'
         and audit['cases'] == 177 and audit['states_metadata'] == 76984
         and audit['recovered_essential_files'] == 1239
         and audit['same177_cases_world_state_order_bound'] is True
         and audit['old_and_e6_parent_entry_scientific_success_bound'] is True
         and audit['source_groups_distinct_law_provenance'] is True
         and audit['Fresh6_read'] is False
         and not audit['unresolved_required_byte_sources'], 'completed original byte audit')
    old_parent, old_result = objects['r3_parent'], objects['r3_result']
    e6_parent, e6_result = objects['e6_parent'], objects['e6_result']
    parent_pass(old_parent)
    parent_pass(e6_parent)
    old_entry_records = [x for x in old_parent['retained_outputs']
                         if x['relative_path'] == 'ENTRY_RESULT.json']
    need(len(old_entry_records) == 1
         and identity(old_entry_records[0]) == identity(p['r3_entry']),
         'R3 entry bound through actual parent retained_outputs field')
    need(identity(old_parent['scientific_result']) == identity(p['r3_result'])
         and identity(e6_parent['scientific_result']) == identity(p['e6_result'])
         and identity(e6_parent['entry_result']) == identity(p['e6_entry']),
         'actual result/entry commitments')
    for entry in (objects['r3_entry'], objects['e6_entry']):
        need(entry['scientific_completed'] is True and entry['entry_exit_code'] == 0
             and not entry['error'], 'original entry completion')
    need(old_result['scientific_completed'] is True
         and not old_result['runtime_denials_observed'], 'completed R3 same-platform result')
    need(e6_result['scientific_completed'] is True and e6_result['finalization_complete'] is True
         and not e6_result['errors'] and not e6_result['denied_events']
         and e6_parent['full_scientific_manifest_verified'] is True, 'complete E6 result')
    e6_protocol, original_binding = objects['e6_protocol'], objects['original_binding']
    need(identity(e6_protocol['binding_pin']) == identity(p['original_binding'])
         and identity(e6_protocol['prior177']['parent']) == identity(p['r3_parent'])
         and identity(e6_protocol['prior177']['result']) == identity(p['r3_result'])
         and identity(objects['e6_intent']['protocol']) == identity(p['e6_protocol']),
         'E6 producer explicitly bound to original R3 producer')
    need(objects['e6_intent']['binding'] == e6_protocol['binding_pin']
         and old_result['models'] == original_binding['models'], 'same original models and binding')
    case_object, locator_object = objects['cases'], objects['locators']
    need(case_object['Fresh6_read'] is False
         and case_object['source_groups_distinct_law_provenance'] is True
         and locator_object['source_groups_distinct_law_provenance'] is True
         and identity(original_binding['cases_pin']) == identity(p['cases']),
         'original case and law-parent identities')
    cases, rows = case_object['cases'], locator_object['rows']
    need(len(cases) == len(rows) == 177 and sum(x['states'] for x in cases) == 76984,
         'all177 original state support')
    need(len({x['case_id'] for x in cases}) == 177, 'unique original cases')
    inventory = {x['name']: x for x in original_binding['inventory']}
    need(len(inventory) == 414, 'original complete input inventory')
    artifacts = {}
    for role, result in (('r3', old_result), ('e6', e6_result)):
        artifacts[role] = {x['path']: x for x in result['fully_completed_artifacts']}
        need(len(artifacts[role]) == len(result['fully_completed_artifacts']), 'unique original artifacts')
    frozen = {x['path']: x for x in protocol['data_files']}
    need(len(frozen) == len(protocol['data_files']) == 1239
         and sum(x['bytes'] for x in frozen.values()) == 4400322,
         'all1239 original data file pins')
    cached, used, out = {}, set(), []
    for ordinal, (case, row) in enumerate(zip(cases, rows)):
        need(row['ordinal'] == ordinal and all(row[k] == case[k] for k in
             ('case_id', 'states', 'root', 'public_id', 'source_group', 'stratum', 'original_exposure')),
             'same case/state/law provenance metadata')
        prefix = 'cases/%03d_%s' % (ordinal, case['case_id'])
        need(identity(row['world']) == identity(case['world'])
             == identity(inventory[case['world']['name']]), 'same original world bytes')
        selected = {'world': row['world']}
        for role, stem in (('r3', 'reference_r3'), ('e6', 'candidate')):
            for suffix in ('ACTIONS.u8', 'independent_VALUES.json.gz', 'learned_VALUES.json.gz'):
                item = row['policies'][role][suffix]
                rel = prefix + '/' + stem + '_' + suffix
                need(identity(item) == identity(artifacts[role][rel]), 'original producer artifact pin')
                if suffix == 'ACTIONS.u8':
                    need(item['bytes'] == case['states'], 'whole original action axis')
                selected[role + '/' + suffix] = item
        for item in selected.values():
            path = item['recovered_path']
            need(path not in used and path in frozen
                 and identity(item) == identity(frozen[path]), 'unique bound original input')
            cached[path] = read_bound(frozen[path])
            used.add(path)
        out.append({'case': case, 'selected': selected})
    need(used == set(frozen), 'no omitted or additional scientific input')
    summary = {'worlds': 177, 'states': 76984, 'files': len(used),
               'bytes': sum(len(x) for x in cached.values()),
               'baseline': 'original completed reference_r3 actions and exact values',
               'laws': list(LAWS), 'law_parents_remain_per_source_group': True,
               'no_historical_NPZ_substitution': True, 'Fresh6_read': False,
               'new_Fraction_parses_during_binding': 0}
    return out, cached, summary
