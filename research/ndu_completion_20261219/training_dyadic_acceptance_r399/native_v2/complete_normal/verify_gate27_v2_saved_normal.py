"""Independent arithmetic and transport joins on the one original native result."""
from fractions import Fraction as F
from pathlib import Path
from math import isqrt
import base64
import hashlib
import json

ROOT = Path('/home/agent/ndu-r399-recovery/native_dyadic27_v2_normal_actual_v1')
PATH = ROOT / 'GATE27_V2_NORMAL_COMPLETE_ACTUAL.json'
EXPECTED = dict(bytes=1291934, sha256='494c6d57c8f7e42d374a4343234fdb1f33be58d1a41eade840ba1d86f8610416')
report = dict(schema='hepta.gate27.native-v2.root-saved-normal.v1', status='STARTED', checks=[], gates=[],
              candidate_imports=0, candidate_calls=0, H_calls=0, model_calls=0)


def pin(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def check(label, condition):
    report['checks'].append(dict(label=label, passed=bool(condition)))
    if not condition:
        raise AssertionError(label)


def unpack(value):
    if isinstance(value, dict):
        if set(value) == {'numerator', 'denominator'}:
            return F(int(value['numerator']), int(value['denominator']))
        if set(value) == {'numerator_hex', 'denominator_hex'}:
            return F(int(value['numerator_hex'], 16), int(value['denominator_hex'], 16))
        return {key: unpack(item) for key, item in value.items()}
    if isinstance(value, list):
        return [unpack(item) for item in value]
    return value


def original(name):
    outer = json.loads(files[name])
    return outer.get('structuredContent') or json.loads(next(x['text'] for x in outer['content'] if x['type'] == 'text'))


try:
    before = PATH.read_bytes()
    report['input_pin'] = pin(before)
    report['source_pin'] = pin(Path(__file__).read_bytes())
    check('whole original actual packet', pin(before) == EXPECTED)
    packet = json.loads(before)
    files = {}
    for item in packet['files']:
        name = item.get('path') or item.get('name') or item.get('filename')
        raw = item['content'].encode()
        check('member ' + name, pin(raw) == dict(bytes=item['bytes'], sha256=item['sha256']))
        check('unique member ' + name, name not in files)
        files[name] = raw
    check('29 original members', len(files) == 29)
    start, status, read = original('START.original.json'), original('STATUS.original.json'), original('READ.original.json')
    check('same original job', start['job']['id'] == status['job_id'] == read['job_id'] == packet['original_job'])
    check('original unique launch', start['reused'] is False and start['job']['request_digest'] == packet['original_digest'])
    check('H0 durable terminal', status['state'] == 'succeeded' and status['exit_code'] == 0 and
          all(status[k] is True for k in ('output_complete', 'output_durable', 'terminal_publication_confirmed')) and
          not status['timed_out'] and not status['automatic_retry'] and not status['cancelled'])
    for name in ('stdout', 'stderr'):
        stream = read[name]
        raw = bytes.fromhex(stream['bytes_hex'])
        check('original stream ' + name, stream['offset'] == 0 and stream['eof'] and
              stream['size'] == stream['next_offset'] == len(raw) and raw.decode() == stream['text'] and
              status['log_bytes'][name] == dict(seen=len(raw), stored=len(raw)) and
              status['log_synced'][name] and not status['log_truncated'][name] and status['log_errors'][name] is None)
        if name == 'stdout':
            check('stdout retained original', raw == files['STDOUT.original.json'] == files['transport_v1/RESULT.json'])
        else:
            check('empty stderr', raw == b'')
    info = original('RESULT_INFO.original.json')
    pieces = []
    for index in range(8):
        page = original(f'RESULT_PAGE.{index:03d}.original.json')
        raw = base64.b64decode(page['data_base64'], validate=True)
        check('result page ' + str(index), page['offset'] == sum(map(len, pieces)) and
              page['next_offset'] == page['offset'] + len(raw) and page['version'] == info['version'] and
              page['path'] == info['path'] and page['size'] == info['size'] and
              hashlib.sha256(raw).hexdigest() == page['chunk_sha256'] and page['eof'] == (index == 7))
        pieces.append(raw)
    raw = b''.join(pieces)
    check('whole native RESULT', raw == files['RESULT.original.json'] and pin(raw) == dict(bytes=info['size'], sha256=info['sha256']))
    result = unpack(json.loads(raw))
    freeze = json.loads(files['RUN_FREEZE.original.json'])
    check('sources unchanged', result['sources_before'] == result['sources_after'] == result['sources_used'] == freeze['files'])
    check('interpreter unchanged', result['interpreter_before'] == result['interpreter_after'] == freeze['interpreter']['pin'])
    check('native actual complete', result['status'] == 'PASS' and result['first_error'] is None and result['secondary_errors'] == [])
    q = result['qualification_returned']
    check('27 complete rows', q['status'] == 'COMPLETE' and len(q['rows']) == 27 and
          (q['real_comparison_entries'], q['direct_returns'], q['expected_refusals'], q['wrapper_arithmetic_returns'], q['injected_comparison_entries']) == (25, 10, 13, 2, 2))
    gates = []
    for row in q['rows']:
        if row.get('journal', {}).get('status') == 'COMPLETE':
            gates.append((row['label'], row['journal']))
        for name, document in row.get('documents', []):
            gate = document.get('gate', {})
            if gate.get('status') == 'COMPLETE':
                gates.append((row['label'], gate))
    check('12 returned arithmetic gates', len(gates) == 12)
    for label, gate in gates:
        vectors = [[F.from_float(float.fromhex(x)) for x in gate[key]['binary64_hex_prefix']]
                   for key in ('old_moments', 'candidate_moments')]
        check(label + ' fixed support', all(len(x) == 128 and all(F(-9, 4) <= y <= F(-1, 4) for y in x) for x in vectors))
        beta = F.from_float(float.fromhex(gate['beta_binary64_hex']))
        moments = [(sum(x, F(0))/128, sum((y*y for y in x), F(0))/128) for x in vectors]
        mean, second = moments[0]
        variance = second - mean*mean
        target, scale = 1 + variance, 1 << 64
        floor = isqrt(target.numerator * scale * scale // target.denominator)
        exact = floor*floor*target.denominator == target.numerator*scale*scale
        lo, hi = F(floor, scale), F(floor if exact else floor + 1, scale)
        lam, rho = (lo + hi)/2, (hi - lo)/2
        gap = beta*rho*rho/(2*lam)
        embedded = [sum((y - beta*(y-mean)**2/(2*lam) - beta*(lam+1/lam-2)/2 for y in x), F(0))/128 for x in vectors]
        lower = embedded[1] - embedded[0] - gap
        expected = dict(accepted=lower > 0, aux_eta=mean, aux_lambda=lam, beta=beta,
                        candidate_embedded_value=embedded[1], delta=F(1), embedded_gain=embedded[1]-embedded[0],
                        improvement_lower=lower, old_embedded_value=embedded[0], old_gap_upper=gap)
        check(label + ' exact complete return', gate['prepared_result'] == expected)
        check(label + ' root enclosure', gate['returned_values']['old_root']['sqrt_lower'] == lo and
              gate['returned_values']['old_root']['sqrt_upper'] == hi and lo*lo <= target <= hi*hi)
        for index, key in enumerate(('old_moments', 'candidate_moments')):
            mu, sec = moments[index]
            check(label + ' ' + key, gate[key]['prepared_result'] == dict(mean=mu, second=sec, variance=sec-mu*mu))
        report['gates'].append(dict(label=label, accepted=lower > 0, exact_atomwise_checked=True))
    check('original after unchanged', PATH.read_bytes() == before)
    report['status'] = 'PASS'
except BaseException as error:
    report.update(status='FAILED', first_error=dict(type=type(error).__name__, message=str(error)))
finally:
    raw = json.dumps(report, sort_keys=True, separators=(',', ':')).encode() + b'\n'
    with (ROOT / 'ROOT_SAVED_NORMAL_JOIN.json').open('xb') as stream:
        stream.write(raw)
    print(json.dumps(dict(status=report['status'], checks=len(report['checks']), gates=len(report['gates']), result=pin(raw))))
raise SystemExit(0 if report['status'] == 'PASS' else 1)
