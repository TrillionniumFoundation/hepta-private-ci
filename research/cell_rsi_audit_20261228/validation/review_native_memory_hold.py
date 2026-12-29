"""Independent saved-byte audit of the signed Q12 native memory qualification."""
import argparse
import gzip
import hashlib
import itertools
import json
from pathlib import Path
import struct
import time

BASE = Path(__file__).resolve().parents[1] / 'native_memory_hold'
LIMIT = 2**64-1


def require(condition, description):
    if not condition:
        raise ValueError(description)


def original(logical):
    manifest = json.loads((BASE/'public/PUBLIC_MANIFEST.json').read_bytes())
    item = next(row for row in manifest['files'] if row['logical_path'] == logical)
    pieces = []
    for part in item['parts']:
        raw = (BASE/'public'/part['path']).read_bytes()
        require(len(raw) == part['bytes'] and hashlib.sha256(raw).hexdigest() == part['sha256'], 'part identity')
        pieces.append(raw)
    raw = b''.join(pieces)
    if item['encoding'] == 'gzip':
        raw = gzip.decompress(raw)
    else:
        require(item['encoding'] == 'identity', 'public encoding')
    require(not item['redactions'] and item['public'] == item['original'], 'original scientific bytes')
    require(len(raw) == item['original']['bytes'] and
            hashlib.sha256(raw).hexdigest() == item['original']['sha256'], 'original identity')
    return raw


def specification(state, operation, address, payload):
    old = state.to_bytes(8,'little')
    values = struct.unpack('<hh',old[:4])
    flags = int.from_bytes(old[4:],'little')
    if flags > 3 or any(not -4096 <= value <= 4096 for value in values):
        return LIMIT
    if any(not (flags & (1<<i)) and value != 0 for i,value in enumerate(values)):
        return LIMIT
    if operation in (0,2):
        if address or payload:
            return LIMIT
        return state if operation == 0 else 0
    if operation != 1 or address not in (0,1) or not -4096 <= payload <= 4096:
        return LIMIT
    new = bytearray(old)
    new[2*address:2*address+2] = payload.to_bytes(2,'little',signed=True)
    new[4:] = (flags | (1<<address)).to_bytes(4,'little')
    return int.from_bytes(new,'little')


def packed(a,b,valid=3):
    return int.from_bytes(struct.pack('<hhI',a,b,valid),'little')


def verify_grids(requests, returns):
    cursor = 0
    for slot,valid in itertools.product(range(2),range(2)):
        for code in range(65536):
            expected = (code << (16*slot)) | (valid << (32+slot))
            require(requests[cursor] == (expected,0,0,0), 'single-slot code and validity grid')
            cursor += 1
    old_states = [0,packed(1,-1),packed(-4096,4096),packed(-4096,0,1)]
    for state,address,payload in itertools.product(old_states,range(2),range(-4096,4097)):
        require(requests[cursor] == (state,1,address,payload), 'payload/address/four-state grid')
        cursor += 1
    bad_states = old_states+[1,4097|(1<<32),61439|(1<<32),LIMIT]
    bad_states += [old_states[1] | (1<<bit) for bit in range(34,64)]
    for request in itertools.product(bad_states,[0,1,2,3,LIMIT],[0,1,2,LIMIT],
            [-2**63,-4097,-4096,-1,0,1,4096,4097,2**63-1]):
        require(requests[cursor] == request, 'invalid and boundary ABI grid')
        cursor += 1
    require(cursor == 334528, 'feedback boundary')
    state = 0
    for _ in range(10000):
        require(requests[cursor][0] == state and returns[cursor] != LIMIT, 'actual feedback carry')
        state = returns[cursor]; cursor += 1
    for address,payload in [(0,-4096),(1,4096)]:
        require(requests[cursor] == (state,1,address,payload), 'boundary writes before hold')
        state = returns[cursor]; cursor += 1
    before_hold = state
    for _ in range(8193):
        require(requests[cursor] == (state,0,0,0) and returns[cursor] == before_hold, 'exact actual hold')
        state = returns[cursor]; cursor += 1
    require(requests[cursor] == (state,2,0,0) and returns[cursor] == 0, 'explicit reset')
    require(cursor+1 == len(returns), 'entire hold phase consumed')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out',required=True,type=Path)
    args = parser.parse_args(); start = time.perf_counter()
    prefix = 'qualification_1/qualification/'
    request_raw = original(prefix+'native/REQUESTS.bin')
    return_raw = original(prefix+'native/RETURNS.bin')
    qualification_raw = original(prefix+'QUALIFICATION.json')
    report = dict(schema='hepta.cell-rsi.independent-native-memory-hold-review.v1',
                  passed=False,new_native_calls=0,new_training_steps=0)
    try:
        require(len(request_raw)%32 == 0 and len(return_raw)%8 == 0, 'whole ABI records')
        requests = list(struct.iter_unpack('<QQQq',request_raw))
        returns = [x[0] for x in struct.iter_unpack('<Q',return_raw)]
        qualification = json.loads(qualification_raw)
        require(len(requests) == len(returns) == 352724, 'complete qualification scope')
        require(qualification['status'] == 'passed' and qualification['sources_unchanged'], 'terminal status')
        for name,raw in [('REQUESTS.bin',request_raw),('RETURNS.bin',return_raw)]:
            require(qualification['artifacts'][name] ==
                    dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest()), 'qualification journal binding')
        for index,(request,observed) in enumerate(zip(requests,returns)):
            require(specification(*request) == observed, 'signed-byte mismatch at '+str(index))
        covered = 0; phases = []
        for phase in qualification['phases']:
            require(phase['first_record'] == covered, 'phase continuity')
            first,count = phase['first_record'],phase['record_count']
            accepted = sum(word != LIMIT for word in returns[first:first+count])
            require(accepted == phase['accepted'] and count-accepted == phase['rejected'], 'phase result count')
            phases.append(dict(name=phase['name'],count=count,accepted=accepted,rejected=count-accepted))
            covered += count
        require(covered == len(returns), 'all records assigned')
        verify_grids(requests, returns)
        report.update(passed=True,recorded_native_returns=len(returns),phases=phases,
                      actual_feedback_steps=10000,actual_consecutive_holds=8193,
                      synthetic_inputs=True,learned_gate_calls=0,
                      exhaustive_scope='All 16-bit codes and validity choices in each slot with the other slot empty; '
                                       'all 8193 payloads, both addresses and four declared prior states. '
                                       'Not all combinations of both legal slots or all 64-bit arguments.',
                      scope='Original-byte reconstruction, independent signed-byte specification and actual-record pairing. '
                            'No new native execution or all-input machine-refinement proof.')
    except Exception as error:
        report['error'] = repr(error)
    report.update(input_sha256={'REQUESTS.bin':hashlib.sha256(request_raw).hexdigest(),
        'RETURNS.bin':hashlib.sha256(return_raw).hexdigest(),
        'QUALIFICATION.json':hashlib.sha256(qualification_raw).hexdigest()},
        reviewer_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        elapsed_seconds=time.perf_counter()-start)
    with args.out.open('x') as stream:
        json.dump(report,stream,indent=2,sort_keys=True);stream.write('\n')
    print(json.dumps(report,indent=2,sort_keys=True))
    raise SystemExit(0 if report['passed'] else 1)


if __name__ == '__main__':
    main()
