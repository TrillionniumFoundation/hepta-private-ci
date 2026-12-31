"""Only inspect retained bytes/JSON/ZIP; no candidate or reference imports or calls."""
import argparse
import hashlib
import json
from pathlib import Path
import stat
import zipfile
import zlib

EXPECTED_RUN = 'd6a69d48836dc579d2f5ac2cabe16183464e53651661bc681ec3dbeb4a7fe52a'
checks = []


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def check(name, value, detail=None):
    checks.append({'check': name, 'passed': bool(value), 'detail': detail})
    if not value:
        raise ValueError(name)


def file(path, limit):
    check('regular:' + str(path), path.is_file() and not path.is_symlink())
    raw = path.read_bytes()
    check('bounded:' + str(path), len(raw) <= limit)
    return raw


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--collection', required=True)
    parser.add_argument('--output', required=True)
    args = parser.parse_args()
    root = Path(args.collection).resolve(strict=True)
    out = Path(args.output)
    out.mkdir(mode=0o700, parents=False, exist_ok=False)
    expected = json.loads(file(root / 'EXPECTED_COLLECTION_V1.json', 65536))
    actual = {}
    for row in expected['files']:
        name = row['name']
        check('collection simple name:' + name, '/' not in name and name.isascii())
        raw = file(root / name, 33554432)
        check('formal collected exact:' + name, pin(raw) == {k: row[k] for k in ('bytes', 'sha256')})
        actual[name] = raw
    check('five formal artifacts', set(actual) == {'TRAINABLE42_EVIDENCE_00.zip',
          'TRAINABLE42_EVIDENCE_01.zip', 'TRAINABLE42_DELIVERY.json', 'stdout.log', 'stderr.log'})
    delivery = json.loads(actual['TRAINABLE42_DELIVERY.json'])
    check('delivery final provisional gate', delivery['schema'] == 'hepta.trainable42.delivery.v1'
          and delivery['passed_before_final_exit'] is True and delivery['scientific_passed'] is True
          and delivery['complete_tree_quiescent'] is True and delivery['primary'] is None
          and delivery['incomplete_archives'] == [])
    members = {}
    originals = out / 'originals'
    originals.mkdir(mode=0o700)
    for group in delivery['archives']:
        name = group['name']
        check('archive own identity:' + name, pin(actual[name]) == {k: group[k] for k in ('bytes', 'sha256')})
        named = {row['path']: row for row in group['members']}
        check('unique expected archive names:' + name, len(named) == len(group['members']))
        with zipfile.ZipFile(root / name) as archive:
            infos = archive.infolist()
            check('archive count:' + name, len(infos) == len(named))
            check('archive name set:' + name, {i.filename for i in infos} == set(named))
            for info in infos:
                relative = info.filename
                check('safe unique member:' + relative, relative not in members and relative.isascii()
                      and len(relative) <= 240 and not relative.startswith('/')
                      and all(part not in ('', '.', '..') for part in relative.split('/')))
                check('stored regular bounded member:' + relative,
                      info.compress_type == zipfile.ZIP_STORED and info.file_size <= 2097152
                      and stat.S_IFMT(info.external_attr >> 16) in (0, stat.S_IFREG))
                raw = archive.read(info)
                check('member CRC:' + relative, zlib.crc32(raw) & 0xffffffff == info.CRC)
                check('member SHA:' + relative, pin(raw) == {k: named[relative][k] for k in ('bytes', 'sha256')})
                destination = originals / relative
                destination.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
                with destination.open('xb') as stream:
                    stream.write(raw)
                check('local original exact:' + relative, destination.read_bytes() == raw)
                members[relative] = raw
    check('all original counts', len(members) == delivery['original_files'] == 211)
    check('all original bytes', sum(len(v) for v in members.values()) == delivery['original_bytes'])
    run_raw = members['RUN_FREEZE_V1.json']
    check('exact frozen RUN', pin(run_raw)['sha256'] == EXPECTED_RUN)
    run = json.loads(run_raw)
    check('exact entry', pin(members['PUBLIC_SOURCE.py']) == {
        'bytes': 182014, 'sha256': 'db00b17168b96de70fdc71431e60a54142aa354a59fefbee94833b8a932e92fa'})
    check('exact packet', pin(members['PACKET.json']) == {
        'bytes': 580736, 'sha256': '380ff3349fb4d077f7bd27d89fc366f4d2afa0c49935b3dc911c029eaf7c4660'})
    packet = json.loads(members['PACKET.json'])
    for row in packet['files']:
        check('packet member original:' + row['path'], members[row['path']] == row['text'].encode('utf-8'))
    for field, prefix in [('source_originals', 'science_source/'), ('transport_files', 'transport/'),
                          ('transport_support_files', 'transport/'), ('prerequisites', 'prerequisites/')]:
        for name, identity in run[field].items():
            check('RUN bound original:' + prefix + name, pin(members[prefix + name]) == identity)
    science = {name[len('actual/science/'):]: pin(raw) for name, raw in members.items()
               if name.startswith('actual/science/')}
    check('134 exact science names', set(science) == set(run['normal_science_paths']) and len(science) == 134)
    check('scientific 32 MiB', sum(v['bytes'] for v in science.values()) <= 33554432)
    def js(name):
        return json.loads(members[name])
    q = js('actual/science/QUALIFICATION.json')
    terminal = js('actual/science/TERMINAL_GATE.json')
    receipt = js('actual/RUN_RECEIPT.json')
    manifest = js('actual/ARTIFACT_MANIFEST.json')
    child = js('actual/CHILD_GATE.json')
    sup = receipt['supervision']
    check('original scientific pass', q['passed'] is True and q['status'] == 'PASSED_FIXED_32_CASES')
    check('32/10 exact', q['candidate_calls_attempted'] == 32 and q['reference_calls_attempted'] == 10)
    check('ten explicit original gates', len(q['gates']) == 10 and all(v is True for v in q['gates'].values()))
    check('original expected case order', [r['id'] for r in q['candidate_cases']] == run['positive_ids']
          + [r[0] for r in run['negative_specs']] and [r['id'] for r in q['reference_cases']] == run['positive_ids'])
    check('ten returns twenty-two rejections', [r['outcome'] for r in q['candidate_cases']]
          == ['RETURNED'] * 10 + ['RAISED'] * 22)
    check('all saved case gates', all(r['passed'] is True for r in q['candidate_cases'] + q['reference_cases']))
    check('reference work10970', q['reference_arithmetic_steps'] == 10970)
    check('original scope NULL', q['full_host_cost'] is None and q['physical_calibration'] is None
          and q['execution_authority'] == 'DENY_ALL' and all(v == 0 for v in q['zero_call_scope'].values()))
    check('transport receipt pass', receipt['passed_before_final_exit'] is True and receipt['primary'] is None
          and receipt['scientific_launch_attempted'] is True and receipt['scientific_process_created'] is True)
    check('actual subtree exit and ECHILD', sup['passed'] is True and sup['scientific_exit_code'] == 0
          and sup['complete_tree_quiescent'] is True and sup['cleanup']['complete'] is True
          and sup['scientific_timeout'] is False and sup['adopted_descendants'] == [])
    check('whole tree bound', sup['scientific_seconds'] <= 270 and receipt['elapsed_before_receipt'] < 285)
    check('source before after unchanged', receipt['source_before'] == receipt['source_after']
          == run['source_originals'])
    transport = dict(run['transport_files']);transport.update(run['transport_support_files'])
    check('transport before after unchanged', receipt['transport_before'] == receipt['transport_after'] == transport)
    for resources in (q['resources_before'], q['resources_after']):
        check('actual scientific resource gates', resources['affinity'] == [0]
              and resources['address_space'] == [536870912, 536870912]
              and resources['file_size'] == [2097152, 2097152]
              and resources['python_version'].startswith('3.12.3')
              and resources['aggregate_cgroup_limit'] is None)
    check('child exact interpreter', child['resources']['python_binary'] == run['python_binary']
          and child['resources']['rlimit_fsize'] == [2097152, 2097152])
    def seal(rows, expected_names):
        mapping = {r['path']: {k: r[k] for k in ('bytes', 'sha256')} for r in rows}
        check('seal unique exact names', len(rows) == len(mapping) and set(mapping) == expected_names)
        check('seal all bytes exact', all(science[name] == value for name, value in mapping.items()))
    case_names = {'SOURCE_BEFORE.json'} | {name for name in science if name.startswith('cases/')
                                                           or name.startswith('partial/candidate_')}
    ref_names = {'REFERENCE_MODULE.json'} | {name for name in science if name.startswith('reference/')
                                                            or name.startswith('partial/reference_')}
    case_seal, ref_seal = js('actual/science/CASE_SEAL.json'), js('actual/science/REFERENCE_SEAL.json')
    check('97 plus seal and31 reference', len(case_names) == 97 and len(ref_names) == 31)
    seal(case_seal['files'], case_names);seal(ref_seal['files'], ref_names)
    seal(terminal['files_before_this_record'], set(science) - {'TERMINAL_GATE.json'})
    check('terminal original true', terminal['passed'] is True and terminal['expected_final_file_count'] == 134)
    module = js('actual/science/REFERENCE_MODULE.json')
    order = [module[k] for k in ('candidate_seal_completed_ns', 'reference_import_started_ns',
                                 'reference_import_completed_ns')]
    check('seal precedes import', order == sorted(order))
    ar = {name[len('actual/'):]: pin(raw) for name, raw in members.items() if name.startswith('actual/')}
    expected_actual = {r['path']: {k: r[k] for k in ('bytes', 'sha256')} for r in manifest['files_excluding_self']}
    excluded = dict(ar);excluded.pop('ARTIFACT_MANIFEST.json')
    check('actual inclusive manifest', expected_actual == excluded and len(ar) == 139
          and manifest['files_including_self'] == len(ar)
          and manifest['bytes_including_self'] == sum(v['bytes'] for v in ar.values())
          and manifest['passed_before_final_exit'] is True and manifest['primary'] is None)
    stdout = json.loads(actual['stdout.log'])
    check('platform stdout after all archival', stdout['passed_before_final_exit'] is True
          and stdout['complete_tree_quiescent'] is True and stdout['primary'] is None
          and stdout['elapsed_seconds'] < 285 and actual['stderr.log'] == b'')
    check('formal provider lifecycle complete', expected['provider_state'] == 'COLLECTED'
          and expected['compute_succeeded'] is True and expected['execute_h_exit_code'] == 0
          and expected['collect_h_exit_code'] == 0 and expected['submit_attempts'] == 1
          and expected['own_release_confirmed'] is True and expected['release_attempts'] == 1)
    collected_bytes = sum(len(v) for v in actual.values())
    check('inclusive collected actual bytes', collected_bytes <= 62914560)
    check('actual host two logs bounded', len(actual['stdout.log']) + len(actual['stderr.log']) <= 131072)
    check('delivery includes its own bytes', delivery['delivery_bytes'] == len(actual['TRAINABLE42_DELIVERY.json']))
    check('retained archive model capacity', delivery['worker_bytes_including_delivery_and_reserves'] <= 92274688
          and delivery['collect_bytes_including_platform_log_reserve'] <= 62914560)
    summary = {'schema': 'hepta.trainable42.actual-readback.v1', 'passed': True,
               'checks': checks, 'check_count': len(checks), 'scientific_files': len(science),
               'actual_files': len(ar), 'archive_members': len(members),
               'collected_files': len(actual), 'collected_bytes': collected_bytes,
               'original_bytes': sum(len(v) for v in members.values()),
               'candidate_calls': 32, 'reference_calls': 10,
               'candidate_work_attempts': q['candidate_work_attempts'],
               'reference_arithmetic_steps': q['reference_arithmetic_steps'],
               'scientific_seconds': sup['scientific_seconds'],
               'transport_seconds': stdout['elapsed_seconds'],
               'all_originals_exact': True, 'archive_crc_and_sha_verified': True,
               'new_candidate_calls': 0, 'new_reference_calls': 0,
               'aggregate_memory_verified': False, 'full_host_cost': None, 'physical_calibration': None,
               'scope': 'Saved-original identity/order/resource/gate audit only; independent ROOT numerical review follows.'}
    raw = (json.dumps(summary, sort_keys=True, indent=2) + '\n').encode()
    (out / 'ARTIFACT_REVIEW_V1.json').write_bytes(raw)
    print(json.dumps({'passed': True, 'report': pin(raw), 'checks': summary['check_count'],
                      'actual_files': len(ar), 'archive_members': len(members), 'collected_bytes': collected_bytes,
                      'candidate_work_attempts': q['candidate_work_attempts'], 'reference_arithmetic_steps': 10970}, sort_keys=True))


if __name__ == '__main__':
    main()
