"""Read the original qualification delivery; never import candidate modules."""
from pathlib import Path
import collections
import hashlib
import json
import zipfile

B = Path(__file__).resolve().parents[1]
OUT = Path(__file__).resolve().parent
P = B / 'runtime_hia_t_memory_pure5_v1'
checks = []


def check(name, value):
    checks.append({'name': name, 'passed': bool(value)})
    if not value:
        raise AssertionError(name)


def read(path):
    return json.loads(path.read_bytes())


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def matches(raw, record):
    return all(pin(raw)[k] == record[k] for k in ('bytes', 'sha256'))


def archive(path, directory, expected, manifest_name):
    raw = path.read_bytes()
    check(str(path.name) + ' full identity', matches(raw, expected))
    with zipfile.ZipFile(path) as z:
        names = z.namelist()
        check(str(path.name) + ' unique safe members', len(names) == len(set(names))
              and all(not n.startswith('/') and '..' not in Path(n).parts for n in names))
        manifest = read(directory / manifest_name)['files']
        check(str(path.name) + ' complete manifest domain', set(names) == set(manifest) | {manifest_name})
        for n in names:
            data = z.read(n)  # Full read verifies the member CRC and EOF.
            check(str(path.name) + ':' + n + ' complete bytes', data == (directory / n).read_bytes())
            if n != manifest_name:
                check(str(path.name) + ':' + n + ' original pin', matches(data, manifest[n]))
    return len(names)


def main():
    hand = read(P / 'ACTUAL_HANDOFF.json')
    for name, record in hand['originals'].items():
        check('handoff ' + name, matches((P / name).read_bytes(), record))
    delivery_count = archive(P / 'COMPLETE_PURE5_ACTUAL.zip', P,
                             hand['archive']['archive'], 'MANIFEST.json')
    original_count = archive(P / 'actual/first_qualification_v1.original.zip', P / 'actual/expanded',
                             hand['originals']['actual/first_qualification_v1.original.zip'], 'FILE_MANIFEST.json')
    status = read(P / 'actual/NORMAL_STATUS.original.json')
    logs = read(P / 'actual/NORMAL_LOGS.original.json')
    check('same recovered normal identity', status['job_id'] == logs['job_id'] == hand['normal_job'])
    check('successful complete durable normal', status['state'] == 'succeeded' and status['exit_code'] == 0
          and status['output_complete'] and status['output_durable'] and status['terminal_publication_confirmed']
          and not any(status[k] for k in ('automatic_retry', 'timed_out', 'cancelled')))
    for stream, expected in (('stdout', 182), ('stderr', 0)):
        actual = (P / ('actual/' + stream + '.original')).read_bytes()
        row = logs[stream]
        check(stream + ' complete original', len(actual) == expected and actual == bytes.fromhex(row['bytes_hex'])
              and actual == row['text'].encode() and row['offset'] == 0 and row['next_offset'] == expected
              and row['size'] == expected and row['eof'] and status['log_synced'][stream]
              and not status['log_truncated'][stream] and status['log_errors'][stream] is None
              and status['log_bytes'][stream] == {'seen': expected, 'stored': expected})
    result = read(P / 'actual/expanded/RESULT.json')
    process = read(P / 'actual/expanded/PROCESS.json')
    check('qualified pure scope only', result['passed'] and result['actual_case_count'] == 5
          and result['new_model_LP_native_codec_target_calls'] == 0 and not result['new_scientific_job']
          and result['forbidden_import_attempts'] == [] and result['model_producer_success_not_claimed'])
    check('normal body successful', process['error'] is None and process['finalization_errors'] == []
          and process['completed_cases'] == 5 and process['passed_before_archive'])
    observations = [json.loads(line) for line in (P / 'actual/expanded/OBSERVATIONS.jsonl').read_text().splitlines()]
    check('all observation sequence', [r['sequence'] for r in observations] == list(range(1, 60)))
    count = collections.Counter(r['kind'] for r in observations)
    check('balanced complete call observations', count == {'request': 29, 'returned': 12, 'raised': 17,
          'M05 cleanup observation': 1})
    outstanding = None
    for row in observations:
        if row['kind'] == 'M05 cleanup observation':
            continue
        value = dict(row['value']['dict_items'])
        if row['kind'] == 'request':
            check('no overlapping request ' + value['label'], outstanding is None)
            outstanding = value['label']
        else:
            check('complete same call ' + value['label'], outstanding == value['label'])
            outstanding = None
    check('no missing original response', outstanding is None)
    check('result observed counts agree', result['observations'] == {'requested': 29, 'returned': 12, 'raised': 17})
    for i, case in enumerate(result['cases'], 1):
        check('case ' + str(i) + ' original', case['case'] == 'M0' + str(i)
              and case['complete_return'] == read(P / ('actual/expanded/M0' + str(i) + '/CASE_RETURN.json'))
              and case['complete_return']['passed'])
    source = read(P / 'source/SOURCE_MANIFEST.json')['files']
    check('complete source unchanged after run', read(P / 'actual/expanded/SOURCE_AFTER.json') == {
        'files': source, 'unchanged': True})
    packet = read(P / 'SOURCE_PACKET.json')
    for name, content in packet['files'].items():
        check('source packet original ' + name, (P / name).read_bytes() == content.encode())
    for name, record in hand['tested_inherited_files'].items():
        check('same inherited memory source ' + name, matches((P / 'source' / name).read_bytes(), record)
              and (P / 'source' / name).read_bytes() == Path(record['original_path']).read_bytes())
    peer = B / 'ndu_T_stopping_independent_review_v1'
    ph = read(peer / 'HANDOFF.json')
    for name, record in ph['files'].items():
        check('stopping independent delivery ' + name, matches((peer / name).read_bytes(), record))
    check('independent fixed-tree scope', ph['saved_word_check_count'] == 122
          and ph['new_scientific_calls'] == 0 and not ph['old_published_files_changed'])
    output = {'schema': 'ndu.T.pre-integration-root-original-review.v1', 'passed': True,
              'checks': len(checks), 'delivery_members': delivery_count, 'original_archive_members': original_count,
              'normal_job': status['job_id'], 'normal_complete_durable_bytes': [182, 0],
              'observations': len(observations), 'new_candidate_or_fixture_calls': 0,
              'full_T_memory_and_scientific_success_established': False,
              'stopping_peer_checks': 122, 'scope': 'Original pure qualification and independent stopping review only'}
    (OUT / 'PURE_AND_PEER_CHECKS.json').write_text(json.dumps(checks, indent=2) + '\n')
    (OUT / 'PURE_AND_PEER_RESULT.json').write_text(json.dumps(output, indent=2) + '\n')
    print(json.dumps(output))


if __name__ == '__main__':
    main()
