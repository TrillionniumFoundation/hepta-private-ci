"""Read the one saved Poisson run; never import or execute its numerical code."""
from pathlib import Path
from fractions import Fraction
from collections import Counter, namedtuple
import hashlib
import json
import zipfile

ROOT = Path(__file__).resolve().parent
SOURCE = Path('/workspace/scratch/29c21622cfa1/runtime_hia_saturated_jump_adapter_v1')
CHECKS = 0
SavedInterval = namedtuple('SavedInterval', 'lo hi')


def require(value, label):
    global CHECKS
    CHECKS += 1
    if not value:
        raise AssertionError(label)


def unpack(value):
    if isinstance(value, dict):
        if set(value) == {'$fraction'}:
            a, b = value['$fraction']
            x = Fraction(int(a), int(b))
            require([str(x.numerator), str(x.denominator)] == [a, b], 'canonical Fraction')
            return x
        if set(value) == {'$tuple'}:
            return tuple(map(unpack, value['$tuple']))
        if set(value) == {'$list'}:
            return list(map(unpack, value['$list']))
        if set(value) == {'$interval'}:
            a, b = map(unpack, value['$interval'])
            require(type(a) is Fraction and type(b) is Fraction and a <= b, 'saved interval endpoints')
            return SavedInterval(a, b)
        require(not any(k.startswith('$') for k in value), 'known saved type tags')
        return {k: unpack(v) for k, v in value.items()}
    require(value is None or type(value) in (str, bool, int), 'no hidden float/opaque type')
    return value


def outer(path):
    return json.loads(json.loads((ROOT / path).read_text())['content'][0]['text'])


def main():
    archive = ROOT / 'first_local_v1.original.zip'
    raw = archive.read_bytes()
    receipt = json.loads((ROOT / 'RECEIPT.original.json').read_text())
    status = outer('ACTUAL_STATUS_001.original.json')
    logs = outer('ACTUAL_LOGS_001.original.json')
    require(status['state'] == 'succeeded' and status['exit_code'] == 0, 'normal exit')
    require(status['output_complete'] and status['output_durable'], 'durable complete normal')
    require(not status['automatic_retry'] and not status['timed_out'], 'no retry/timeout')
    for stream, expected in [('stdout', 1523), ('stderr', 0)]:
        s = logs[stream]
        require(s['offset'] == 0 and s['next_offset'] == s['size'] == expected and s['eof'], stream)
        b = bytes.fromhex(s['bytes_hex'])
        require(len(b) == expected and b.decode() == s['text'], stream + ' original bytes')
        (ROOT / (stream + '.original')).write_bytes(b)
    normal = json.loads(bytes.fromhex(logs['stdout']['bytes_hex']))
    require(receipt['passed'] and receipt['failure'] is None and not receipt['finalization_errors'], 'receipt')
    pin = receipt['archive']['archive']
    require(len(raw) == pin['bytes'] == 5076577 and hashlib.sha256(raw).hexdigest() == pin['sha256'], 'whole ZIP')
    require(normal['archive'] == pin and normal['passed'], 'normal binds archive')
    rp = normal['receipt']
    rb = (ROOT / 'RECEIPT.original.json').read_bytes()
    require(len(rb) == rp['bytes'] and hashlib.sha256(rb).hexdigest() == rp['sha256'], 'normal binds receipt')
    with zipfile.ZipFile(archive) as z:
        names = z.namelist()
        require(len(names) == len(set(names)) == 40, 'complete member names')
        declared = {x['name']: x for x in receipt['archive']['members']}
        require(set(names) == set(declared), 'complete receipt inventory')
        payload = {}
        for name in names:
            b = z.read(name)
            r = declared[name]
            require(len(b) == r['bytes'] and hashlib.sha256(b).hexdigest() == r['sha256'], name)
            require(z.getinfo(name).CRC == r['crc32'], name + ' CRC')
            payload[name] = b
        manifest = json.loads(payload['FILE_MANIFEST.json'])
        require(set(x['name'] for x in manifest['members']) == set(names) - {'FILE_MANIFEST.json'}, 'pre-self inventory')
        for x in manifest['members']:
            b = payload[x['name']]
            require(len(b) == x['bytes'] and hashlib.sha256(b).hexdigest() == x['sha256'], 'manifest ' + x['name'])
        before, after = (json.loads(payload[n]) for n in ('SOURCE_BEFORE.json', 'SOURCE_AFTER.json'))
        require(before == after == receipt['source_before'] == receipt['source_after'], 'source before/after')
        for x in before['members']:
            b = payload['source_originals/' + x['name']]
            require(b == (SOURCE / x['name']).read_bytes(), 'source identity ' + x['name'])
        require(payload['SOURCE_MANIFEST.original.json'] == (SOURCE / 'SOURCE_MANIFEST.json').read_bytes(), 'source manifest')
        require(payload['INPUT_B2_RESULT.original.json'] == (SOURCE / 'inputs/B2_RESULT.original.json').read_bytes(), 'whole old input')
        result = json.loads(payload['RESULT.json'])
        require(payload['RESULT.json'] == (ROOT / 'RESULT.original.json').read_bytes(), 'public result bytes')
        require(result['passed_before_archive'] and result['body_returned'], 'complete body')
        require(result['counts'] == receipt['counts'] == normal['counts'], 'all final counts')
        require(result['counts']['requested'] == result['counts']['attempted'] == result['counts']['returned'] == result['counts']['retained'] == 396, '396 complete calls')
        index = unpack(json.loads(payload['RECORD_INDEX.json']))
        records = []
        offset = 0
        for number, (line, saved) in enumerate(zip(payload['TRACE.jsonl'].splitlines(keepends=True), index), 1):
            raw_record = json.loads(line)
            rec = unpack(raw_record)
            expected = {'sequence': number, 'bytes': len(line), 'offset': offset,
                        'sha256': hashlib.sha256(line).hexdigest(),
                        **{k: rec[k] for k in ('case', 'event', 'role')}}
            require(saved == expected and rec['sequence'] == number, 'journal record identity')
            offset += len(line)
            records.append(rec)
        require(len(records) == len(index) == 883 and offset == len(payload['TRACE.jsonl']) == 1571379, 'full journal EOF')
        def dereference(pin):
            require(pin == index[pin['sequence'] - 1], 'complete return reference')
            return records[pin['sequence'] - 1]
        calls = unpack(json.loads(payload['CALLS.json']))
        require(len(calls) == 396, 'full call ledger')
        for number, c in enumerate(calls, 1):
            require(c['id'] == number and c['attempted'] and c['returned'] and c['retained'] and c['expected_exception'] is None, 'call state')
            for event in ('request', 'return'):
                rec = dereference(c[event])
                require(rec['call_id'] == number and rec['role'] == c['role'] and rec['case'] == c['case'] and rec['event'] == event, 'call binding')
            require(c['request']['sequence'] < c['return']['sequence'], 'request precedes return')
        ordinary = [r for r in records if r['event'] == 'check']
        require(len(ordinary) == 16 and all(r['value']['passed'] for r in ordinary), '16 checks')
        body = unpack(json.loads(payload['FULL_RETURN.json']))
        require(body['cases'] == 2 and body['calls'] == result['counts'], 'full body counts')
        summary = []
        for row in body['rows']:
            model, solved = row['model'], row['certificate']
            require(dereference(row['model_return'])['value'] == model, 'full row model')
            require(dereference(row['solve_return'])['value'] == solved, 'full row solver')
            require(all(x <= 0 for x in model['exact_a']), 'saved nonpositive drift at Stop')
            require(solved['exact_jump_control_optimum_bounds'] == (Fraction(0), Fraction(0)), 'exact J optimum zero')
            require(solved['recommended_rates'] == (Fraction(0),) * 4 and solved['recommended_exact_control_gap_upper'] == 0, 'same feasible zero witness and gap')
            require(solved['finite_horizon_ODE_solution'] is None and solved['feedback_policy'] is None, 'local scope')
            summary.append({'episode_id': row['episode_id'], 'anchor_fraction': str(model['u_anchor']),
                'saved_a_fraction': [str(x) for x in model['exact_a']],
                'saved_J_bounds': ['0', '0'], 'saved_rates': ['0'] * 4, 'saved_gap': '0',
                'saved_H_bounds_fraction': [str(x) for x in solved['exact_jump_Hamiltonian_bounds']]})
        report = {'status': 'PASS_SAVED_ARCHIVE_READBACK', 'checks': CHECKS, 'archive_bytes': len(raw),
            'archive_sha256': pin['sha256'], 'archive_members': 40, 'journal_records': 883,
            'complete_named_calls': 396, 'ordinary_saved_checks': 16, 'rows': summary,
            'original_normal': status['job_id'], 'original_wall_seconds': float.fromhex(receipt['wall_seconds_hex']),
            'new_risk_QP_model_native_codec_target_calls': 0, 'new_ODE_or_policy_optimization': False,
            'scope': 'Whole saved bytes/types/call bindings and exact retained conclusions; no numerical re-execution.'}
        (ROOT / 'ROOT_COMPLETE_READBACK.json').write_text(json.dumps(report, indent=2) + '\n')
        print(json.dumps({k: v for k, v in report.items() if k != 'rows'}))


if __name__ == '__main__':
    main()
