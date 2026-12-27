"""Bind saved lazy labels and pages; no Fraction, Gamma or value arithmetic."""
import json

OLD_KEY = 'wsp601614-all177-two-law-lazy-envelope-20261221-v1'

def need(ok, why):
    if not ok:
        raise ValueError(why)

def identity(x):
    return {k: x[k] for k in ('bytes', 'sha256')}

def bad_constant(value):
    raise ValueError('nonfinite JSON constant: ' + value)

def decode(raw):
    return json.loads(raw, parse_constant=bad_constant)

def bind(protocol, read_bound, original_body):
    pp = protocol['lazy_producer']
    need(set(pp) == {'parent', 'entry', 'result', 'index', 'manifest', 'protocol', 'byte_review'},
         'seven actual producer and byte-review roles')
    obj = {k: decode(read_bound(v)) for k, v in pp.items()}
    parent, entry, result, index = (obj[k] for k in ('parent', 'entry', 'result', 'index'))
    need(parent['scientific_key'] == OLD_KEY and parent['overall_passed'] is True
         and parent['scientific_completed'] is True and parent['collection_complete'] is True
         and parent['full_scientific_manifest_verified'] is True
         and parent['ending_source_readback_passed'] is True
         and parent['child_returncode'] == 0 and parent['child_launch_attempts'] == 1
         and not parent['timeout'] and not parent['unknown_launch_outcome']
         and not parent['errors'], 'complete original lazy parent')
    need(identity(parent['output_archive']) == identity(protocol['lazy_archive_reference']),
         'previously fully retained original archive commitment')
    need(entry['key'] == result['key'] == obj['protocol']['key'] == OLD_KEY
         and entry['scientific_completed'] is True and entry['entry_exit_code'] == 0
         and not entry['errors'] and not entry['runtime_denials']
         and result['scientific_completed'] is True and not result['errors']
         and not result['denied_events'] and result['output_poisoned'] is False
         and identity(entry['result']) == identity(pp['result'])
         and identity(result['output_index']) == identity(pp['index']),
         'original entry/result/index completion')
    need(result['counts']['state_plan_rows_completed'] == 76984
         and result['counts']['worlds_completed'] == 177 and result['Fresh6_read'] is False,
         'whole frozen support, not a successful subset')
    need(obj['protocol']['provenance'] == protocol['provenance']
         and obj['protocol']['data_files'] == protocol['data_files'],
         'same1239 inputs and both completed original value producers')
    review = obj['byte_review']
    need(review['passed'] is True and review['state_rows_verified'] == 76984
         and review['gamma_records_verified'] == 307936
         and identity(review['process_receipt']) == identity(pp['parent'])
         and identity(review['scientific_result']) == identity(pp['result'])
         and identity(review['output_archive']) == identity(parent['output_archive'])
         and review['manifest_sha256'] == pp['manifest']['sha256'],
         'original after-only complete page and archive review')
    retained = {x['relative_path']: x for x in parent['retained_outputs']}
    manifest = {x['name']: x for x in obj['manifest']['files']}
    records = {x['name']: x for x in index['files']}
    need(len(retained) == len(parent['retained_outputs'])
         and len(manifest) == len(obj['manifest']['files'])
         and len(records) == len(index['files']) and not index['poisoned'],
         'unique original manifests')
    for role, name in [('entry', 'ENTRY_RESULT.json'), ('result', 'RESULT.json'),
                       ('index', 'OUTPUT_INDEX.json')]:
        need(identity(retained['scientific/' + name]) == identity(pp[role])
             == identity(manifest['work/scientific/' + name]),
             'actual parent and archive bind complete metadata')
    need(identity(manifest['frozen/PROTOCOL_FROZEN.json']) == identity(pp['protocol']),
         'original science protocol was archived unchanged')
    files = {x['name']: x for x in protocol['lazy_files']}
    need(len(files) == len(protocol['lazy_files']) == 747, 'all177 summaries/plans and393 pages')
    cached = {}
    for name, desc in files.items():
        need('/' not in name and name in records
             and records[name]['complete'] is True and records[name]['fsync_completed'] is True
             and identity(desc) == identity(records[name])
             == identity(retained['scientific/' + name])
             == identity(manifest['work/scientific/' + name]),
             'all original lazy data commitments')
        cached[name] = read_bound(desc)
    need(len(result['cases']) == len(original_body) == 177, 'same full177 case axis')
    summaries, used = [], set()
    for ordinal, (rc, old) in enumerate(zip(result['cases'], original_body)):
        case = old['case']
        need(rc['ordinal'] == ordinal and all(rc[k] == case[k] for k in
             ('case_id', 'states', 'source_group', 'stratum')), 'same original ordered case metadata')
        name = rc['summary_file']['name']
        need(name == 'WORLD_%03d_SUMMARY.json' % ordinal
             and identity(rc['summary_file']) == identity(files[name]), 'original world summary pin')
        s = decode(cached[name]);used.add(name)
        need(s['summary']['ordinal'] == ordinal and s['summary']['case_id'] == case['case_id']
             and s['summary']['states'] == case['states'], 'summary whole state axis')
        plan = s['abstract_plan'];pn = plan['name']
        need(pn == 'WORLD_%03d_ABSTRACT_PLAN.u8' % ordinal
             and identity(plan) == identity(files[pn]) and len(cached[pn]) == case['states'],
             'original abstract plan incl255, not a deployed policy')
        used.add(pn)
        for j, part in enumerate(s['pages']['parts']):
            pn = part['name']
            need(pn == 'WORLD_%03d_ROWS_%03d.jsonl' % (ordinal, j)
                 and pn not in used and identity(part) == identity(files[pn])
                 and part['complete'] is True and part['fsync_completed'] is True,
                 'complete original page sequence')
            used.add(pn)
        summaries.append(s)
    need(used == set(files), 'no omitted or extra label files')
    return summaries, cached, {'original_key': OLD_KEY, 'cases': 177, 'states': 76984,
        'saved_label_files': len(files), 'saved_label_bytes': sum(len(x) for x in cached.values()),
        'new_value_or_Gamma_arithmetic': 0, 'complete_producer_chain': True}

def rows_for_world(summary, cached, expected_n):
    rows = []
    plan = cached[summary['abstract_plan']['name']]
    for part in summary['pages']['parts']:
        need(part['first_state'] == len(rows), 'complete ascending page prefix')
        lines = cached[part['name']].splitlines()
        need(len(lines) == part['completed_row_writes'] <= 256, 'original bounded page count')
        for line in lines:
            need(len(line) + 1 <= 65536, 'original bounded row')
            row = decode(line)
            need(type(row) is list and len(row) == 9 and row[0] == len(rows)
                 and len(rows) < expected_n and row[5] == plan[len(rows)],
                 'saved row and complete original plan byte')
            rows.append(row)
    need(len(rows) == expected_n == summary['pages']['completed_row_writes']
         and rows[0] == summary['summary']['root_record'], 'complete saved labels and root0')
    return rows
