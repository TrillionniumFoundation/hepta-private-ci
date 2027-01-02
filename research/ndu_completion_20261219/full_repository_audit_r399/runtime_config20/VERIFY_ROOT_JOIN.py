"""Join the next complete source reviews to the accepted canonical ledger."""
import hashlib
import json
from pathlib import Path

ROOT = Path('/home/agent/ndu-r399-root-v14')
checks = []


def check(label, value):
    checks.append({'id': label, 'passed': bool(value)})
    if not value:
        raise AssertionError(label)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def oid(raw):
    return hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest()


def pinned(name, size, digest):
    raw = (ROOT / name).read_bytes()
    check('whole:' + name, len(raw) == size and sha(raw) == digest)
    return json.loads(raw)


packet = pinned('R399_CANONICAL_RUNTIME20_PACKET.json', 1216643,
                '987c3dcc6976cc2ed6e47cfc97e948c357cd527d503f232bd971d6c9f6cc1704')
parent = pinned('CANONICAL_CONFIG26_AFTER.json', 314724,
                'a303e45f34536be7bbbb7718c88edf837f52f5d784a5ed4914858f68e3d048a1')
after = pinned('R399_CANONICAL_RUNTIME20_AFTER.json', 311704,
               'c99fe163029abdc5545ac41bf57e75a67e639f7d5beef99cae0cd7ed7037a714')
prior = json.loads((ROOT / 'CANONICAL_CONFIG26_ROOT_JOIN.json').read_bytes())
check('accepted_parent', prior['status'] == 'PASS' and prior['accepted'] == 2066
      and prior['remaining'] == 1832 and prior['canonical_denominator'] == 3898
      and prior['remaining_blob'] == '942bd5ca69f1298a1b94654fcd017664b7fd1962')
members = {}
for item in packet['files']:
    name, raw = item['name'], item['content'].encode()
    check('member:' + name, name not in members and len(raw) == item['bytes']
          and sha(raw) == item['sha256'])
    if 'git_blob' in item:
        check('member_git_oid:' + name, oid(raw) == item['git_blob'])
    members[name] = raw
check('76_members', len(members) == 76)
delta = json.loads(members['CANONICAL_DELTA.json'])
rows = delta['removed_exact_original_rows']
ledger = json.loads(members['READING_LEDGER.json'])['files']
current = json.loads(members['CURRENT_FIXED_MAIN_IDENTITY.json'])
support = json.loads(members['SUPPORT_SCOPE.json'])
check('same_canonical', packet['baseline'] == delta['baseline'] == prior['canonical_ref'])
check('counts', len(parent) == 1832 and len(after) == 1812 and len(rows) == len(ledger) == 20)
paths = {r['path'] for r in rows}
check('unique_parent_paths', len({r['path'] for r in parent}) == 1832 and len(paths) == 20)
check('exact_removed_rows', [r for r in parent if r['path'] in paths] == rows)
check('ordered_all_field_remaining', [r for r in parent if r['path'] not in paths] == after)
check('fixed_main_scope', current['fixed_ref'] == 'dd52ca88ae20d740c6ea8e1f6b38b16fd9d67fef'
      and current['whole_file_reads'] == len(current['rows']) == 20)
total_bytes = total_lines = range_count = 0
for row, entry, now in zip(rows, ledger, current['rows']):
    path = row['path']
    raw = members['originals/' + path]
    check('source:' + path, len(raw) == row['size'] == entry['bytes']
          and oid(raw) == row['sha'] == entry['git_blob'])
    check('correspondence:' + path, entry['path'] == now['path'] == path)
    lines = len(raw.decode().splitlines())
    check('line_count:' + path, entry['lines'] == lines)
    next_line = 1
    for span in sorted(entry['ranges'], key=lambda r: r['start']):
        check('continuous_range:' + path + ':' + str(span['start']),
              span['path'] == path and span['start'] == next_line
              and span['start'] <= span['end'] <= lines and bool(span['reading_origin']))
        next_line = span['end'] + 1
        range_count += 1
    check('complete_eof:' + path, next_line == lines + 1)
    note = json.loads(members['notes/' + path + '.json'])
    check('semantic_note:' + path, bool(note['scope']) and bool(note['observations'])
          and all(v == 0 for v in note['execution'].values()))
    response = json.loads(members[now['raw_member']])
    body = response['structuredContent']
    check('current_original_response:' + path, not response.get('isError')
          and body['content'].encode() == raw and body['sha'] == row['sha']
          and now['sha256'] == sha(raw) and now['bytes'] == len(raw)
          and current['fixed_ref'] in body['display_url'] and now['whole_equal_baseline'])
    total_bytes += len(raw)
    total_lines += lines
check('complete_source_population', total_bytes == 464352 and total_lines == 12439)
check('support_zero_credit', support['coverage_credit'] == 0)
check('metadata_not_functional_execution', all(v == 0 for v in
      json.loads(members['METADATA_CHECKS.json'])['executions'].values()))
result = {
    'schema': 'hepta.canonical-runtime20-root-join.v1', 'status': 'PASS',
    'canonical_ref': prior['canonical_ref'], 'canonical_denominator': 3898,
    'prior_accepted': 2066, 'added_complete_peer_reviews': 20,
    'accepted': 2086, 'remaining': 1812, 'support_credit': 0,
    'parent_acceptance_commit': 'eeee0b63e5ab5aa7818905bfac570c1670b44303',
    'parent_remaining_blob': '942bd5ca69f1298a1b94654fcd017664b7fd1962',
    'remaining_blob': '2fea52736dc16e4ce92a2ffbb574a9d29f4a40d0',
    'peer_packet_blob': 'ae7ec734422ac765a9a4f24a76b7428d3950c555',
    'complete_review_bytes': total_bytes, 'complete_review_lines': total_lines,
    'continuous_ranges': range_count, 'root_reviewed_all20_semantic_notes': True,
    'root_independent_whole_source_identity_and_ledger_join': True,
    'current_main_full_coverage_claimed': False, 'normal_fix_tests': 'UNRUN',
    'check_count': len(checks), 'checks': checks,
}
with (ROOT / 'R399_CANONICAL_RUNTIME20_ROOT_JOIN.json').open('x') as out:
    json.dump(result, out, ensure_ascii=False, sort_keys=True, indent=2)
    out.write('\n')
print(json.dumps({k: v for k, v in result.items() if k != 'checks'}, sort_keys=True))
