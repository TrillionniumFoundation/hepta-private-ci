"""Read saved bytes and integer identities only; no Core/model/native evaluation."""
from pathlib import Path
import base64
import hashlib
import json
import re
import zipfile

ROOT = Path('/workspace/scratch/29c21622cfa1')
OUT = ROOT / 'root_q13_composed_actual_v1'
SOURCE = ROOT / 'ndu_text_q13_hia_composed_v1'


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def check(condition, name):
    if not condition:
        raise ValueError(name)


def save(path, raw):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('xb') as f:
        f.write(raw)


def main():
    archive = OUT / 'first_extraction_v1.original.zip'
    receipt = json.loads((OUT / 'first_extraction_v1.RECEIPT.original.json').read_bytes())
    check(receipt['passed'] and receipt['extraction_passed'] and receipt['error'] is None
          and receipt['late_errors'] == [] and not receipt['retry'], 'actual receipt success')
    for key in ('new_Core_reference_calls', 'new_HIA_calls', 'new_model_codec_target_calls', 'new_quantizations'):
        check(receipt[key] == 0, 'no new execution: ' + key)
    preservation = receipt['preservation']
    check(pin(archive.read_bytes()) == {k: preservation['archive'][k] for k in ('bytes', 'sha256')}, 'archive pin')
    with zipfile.ZipFile(archive) as z:
        names = z.namelist()
        check(len(names) == len(set(names)) == 2451, 'complete unique namespace')
        data = {n: z.read(n) for n in names}
    inventory = {n: pin(b) for n, b in data.items()}
    recorded = {r['path']: {k: r[k] for k in ('bytes', 'sha256')} for r in preservation['members']}
    check(inventory == recorded and preservation['member_count'] == 2451
          and preservation['full_member_sha_eof_crc_checked'] and preservation['passed'], 'receipt all original members')
    manifest = json.loads(data['OUTER_FILE_MANIFEST.json'])['members']
    check(set(names) == {r['path'] for r in manifest} | {'OUTER_FILE_MANIFEST.json'}, 'outer manifest namespace')
    for r in manifest:
        check(inventory[r['path']] == {k: r[k] for k in ('bytes', 'sha256')}, 'outer member identity')
    before = json.loads(data['SOURCE_BEFORE.json'])
    after = json.loads(data['SOURCE_AFTER.json'])
    check(after['original'] == before == after['execution_copy'], 'original and execution source unchanged')
    source_rows = before['members'] + [dict(path='SOURCE_MANIFEST.json', **before['manifest'])]
    check(len(source_rows) == 23, 'all frozen sources')
    for row in source_rows:
        b = (SOURCE / row['path']).read_bytes()
        check(pin(b) == {k: row[k] for k in ('bytes', 'sha256')}, 'local frozen member')
        check(data['frozen_package/' + row['path']] == b, 'retained source original bytes')
    check(data['BINDING.original.json'] == (ROOT / 'runtime_hia_q13_composed_source_preparation_v1/ROOT_BINDING.json').read_bytes(), 'binding unchanged')
    check(data['EXTRACTION_RESULT.json'] == data['extract/RESULT.json'], 'inner and outer result same bytes')
    result = json.loads(data['EXTRACTION_RESULT.json'])
    check(result['passed'] and result['error'] is None and result['cleanup_errors'] == [], 'complete extractor result')
    check(result['counts'] == {'checks': 25066, 'failed_calls': 0, 'requests': 777, 'returns': 777}, 'actual metadata counts')
    check(result['classes_completed'] == 752 and result['planned_hia_cases'] == 4512
          and result['actual_hia_calls'] == 0 and result['new_dot_or_Core_evaluations'] == 0, 'metadata scope')
    checks = [json.loads(b) for b in data['extract/CHECKS.jsonl'].splitlines()]
    check(len(checks) == 25066 and all(v['index'] == i + 1 and v['passed'] is True for i, v in enumerate(checks)), 'all checks complete and true')
    requests = sorted(n for n in names if re.fullmatch(r'extract/CALL_\d{4}_[^.]+\.REQUEST\.json', n))
    check(len(requests) == 777, 'all named metadata requests')
    for i, n in enumerate(requests):
        check(int(n.split('CALL_')[1][:4]) == i, 'named request ordinal')
        prefix = n.removesuffix('.REQUEST.json')
        c = json.loads(data[prefix + '.CHECKS.json'])
        check(c['all_passed'] and all(v is True for v in c['checks'].values()), 'individual check report')
        row = c['return']
        check(inventory['extract/' + row['path']] == {k: row[k] for k in ('bytes', 'sha256')}
              and 'extract/' + row['path'] == prefix + '.RETURN.json', 'actual return complete identity')
    mapping = json.loads(data['extract/COMPOSITION_MAP.json'])
    cases = mapping['cases']
    check(len(cases) == 4512 and len(mapping['classes']) == 752 and mapping['edges_per_class'] == 5
          and mapping['native_actuals_not_yet_present'] is True, 'full mapping and remaining actual-native obligation')
    edges = 0
    for g, c in enumerate(cases):
        check(c['global_case'] == g and c['batch'] == g // 188 and c['case_in_batch'] == g % 188
              and c['class_index'] == g // 6 and c['step'] == g % 6, 'case coordinate closure')
        expected_edges = [] if g % 6 < 4 else ([{'argument_index': j, 'from_global_case': g - 4 + j} for j in range(4)] if g % 6 == 4 else [{'argument_index': 0, 'from_global_case': g - 1}])
        check(c['incoming_edges'] == expected_edges, 'five explicit dependencies per class')
        for edge in expected_edges:
            check(c['arguments_decimal_strings'][edge['argument_index']] == cases[edge['from_global_case']]['expected_u64_decimal_string'], 'saved producer to consumer exact integer')
            edges += 1
        values = c['arguments_decimal_strings'] + [c['expected_u64_decimal_string']]
        check(all(type(v) is str and v.isdecimal() and 0 <= int(v) < 2**64 and str(int(v)) == v for v in values), 'lossless u64 decimal strings')
    check(edges == 3760, 'all composition edges')
    check(len(result['workloads']) == 24, 'all batches')
    workloads = []
    for b, row in enumerate(result['workloads']):
        check(row['batch'] == b and row['cases'] == 188 and row['global_slice'] == [b*188, (b+1)*188], 'batch range')
        for key in ('workload', 'base64', 'mapping', 'complete_return'):
            rec = row[key]
            check(inventory['extract/' + rec['path']] == {k: rec[k] for k in ('bytes', 'sha256')}, 'batch complete original identity')
        raw = data['extract/' + row['workload']['path']]
        check(base64.b64decode(data['extract/' + row['base64']['path']], validate=True) == raw, 'base64 lossless')
        check(json.loads(data['extract/' + row['mapping']['path']]) == cases[b*188:(b+1)*188], 'batch mapping complete')
        w = json.loads(raw)
        check(len(w['cases']) == 188, 'bounded workload')
        for j, actual in enumerate(w['cases']):
            c = cases[b*188+j]
            check(actual['function'] == 'q13_compose'
                  and actual['arguments'] == [int(v) for v in c['arguments_decimal_strings']] + [c['mode_boolean']]
                  and actual['expected'] == {'status': 'returned', 'values': [int(c['expected_u64_decimal_string'])]}, 'workload exact saved case')
        save(OUT / 'retained_workloads' / row['workload']['path'], raw)
        workloads.append({'batch': b, **row['workload']})
    status = json.loads((OUT / 'EXTRACTION_STATUS.original.json').read_bytes())
    logs = json.loads((OUT / 'EXTRACTION_LOGS.original.json').read_bytes())
    check(status['job_id'] == logs['job_id'] == '1a2b99378ec-49c7-1715'
          and status['state'] == 'succeeded' and status['exit_code'] == 0 and status['output_complete']
          and not status['timed_out'] and not status['automatic_retry'], 'actual normal success')
    for stream in ('stdout', 'stderr'):
        part = logs[stream]
        raw = bytes.fromhex(part['bytes_hex'])
        check(part['offset'] == 0 and part['eof'] and raw.decode() == part['text']
              and len(raw) == part['next_offset'] == part['size'] == status['log_bytes'][stream]['seen'] == status['log_bytes'][stream]['stored'], 'complete actual normal stream')
    check(logs['stderr']['size'] == 0 and logs['stdout']['size'] == 392
          and json.loads(logs['stdout']['text'])['passed'], 'outer success conjunction')
    for n in ('EXTRACTION_RESULT.json', 'PROCESS.json', 'SOURCE_AFTER.json', 'extract/COMPOSITION_MAP.json'):
        save(OUT / 'readback_selected' / n, data[n])
    report = {'passed': True, 'scope': 'full saved-byte, metadata-counter and mapping closure; no Core arithmetic or actual native evaluation',
              'normal_job': status['job_id'], 'archive': pin(archive.read_bytes()), 'members': 2451,
              'expanded_bytes': sum(len(v) for v in data.values()), 'source_files': 23,
              'named_metadata_pairs': 777, 'saved_checks': 25066, 'classes': 752, 'batches': 24,
              'planned_cases': 4512, 'saved_composition_edges': edges, 'actual_HIA_calls': 0,
              'original_class_return_semantic_peer': 'independent reader assigned; this root reader checks saved map and archive bytes without replay',
              'workloads': workloads, 'cpu_user_seconds': receipt['process']['cpu_user_seconds'],
              'total_wall_seconds': receipt['total_wall_seconds']}
    save(OUT / 'ROOT_COMPLETE_READBACK.json', (json.dumps(report, indent=2) + '\n').encode())
    print(json.dumps({k: v for k, v in report.items() if k != 'workloads'}))


if __name__ == '__main__':
    main()
