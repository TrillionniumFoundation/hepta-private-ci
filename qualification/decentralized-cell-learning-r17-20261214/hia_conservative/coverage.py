"""Full preserved development-panel coverage; no new model or native execution."""
import argparse
from collections import Counter
import gzip
import hashlib
import importlib.util
import json
from pathlib import Path
import struct

from predicate import conservative_gate, refusal_reasons, M_MIN, M_MAX, NORM_MAX

NORM_SHA = '131ac544156fa2b639e9d4117bc3a57409617582c2e7d99af4e7b6e12c129f82'
HANDOFF_SHA = '5914f4f4d11c019ca14b2c063eed4b3274371bfd0e13b57e97f346ffe9a3dbac'
EXACT_GATE_SHA = '97d4cb4e974b7e917d1caa22234b6dfe7ffeda905c5ebb3f8ad0e4518882d78f'
ORIGINAL_PAIRS_SHA = '20c90b8fc4e1d39fc1a1dce358b49c399af9e85653d35055beaee5673248dbba'


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def checked(path, expected):
    raw = path.read_bytes()
    require(sha(raw) == expected, 'input identity: ' + str(path))
    return raw


def split(value):
    require(type(value) is int and 0 <= value < 2**128, 'norm domain')
    return value >> 64, value & (2**64-1)


def boundary_checks(exact):
    # name, six inputs, conservative expected; exact acceptance is recorded separately.
    cases = [
        ('tight_worst_accepted', (M_MIN,128,0,NORM_MAX,0,NORM_MAX), True),
        ('max_gap', (M_MAX,128,0,NORM_MAX,0,NORM_MAX), True),
        ('zero_norms', (M_MIN,128,0,0,0,0), True),
        ('below_gap_threshold', (M_MIN-1,1,0,0,0,0), False),
        ('small_positive_gap', (1,1,0,0,0,0), False),
        ('left_norm_above_cap', (M_MIN,1,0,NORM_MAX+1,0,0), False),
        ('right_norm_above_cap', (M_MIN,1,0,0,0,NORM_MAX+1), False),
        ('left_high_limb', (M_MAX,1,1,0,0,0), False),
        ('right_high_limb', (M_MAX,1,0,0,1,0), False),
        ('zero_gap', (0,1,0,0,0,0), False),
        ('gap_over_profile', (M_MAX+1,1,0,0,0,0), False),
        ('zero_query', (M_MIN,0,0,0,0,0), False),
        ('query_over_profile', (M_MIN,129,0,0,0,0), False),
    ]
    records = []
    for name, args, expected in cases:
        got = conservative_gate(*args)
        old = exact.gate_u64(*args)
        require(got == expected, 'named boundary: ' + name)
        require(not got or old, 'boundary subset: ' + name)
        require(got == (not refusal_reasons(*args)), 'boundary refusal accounting')
        records.append(dict(name=name, arguments=list(args), conservative=got, original_exact=old,
                            refusal_reasons=refusal_reasons(*args)))
    require(2*128*(2*NORM_MAX) == 2**40-512 < 2**40 == 256*M_MIN*M_MIN,
            'symbolic boundary arithmetic')
    return records


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--norms', required=True, type=Path)
    parser.add_argument('--handoff', required=True, type=Path)
    parser.add_argument('--exact-gate', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    require(not args.output.exists(), 'create-only output directory')
    norm = json.loads(checked(args.norms, NORM_SHA))
    handoff = json.loads(checked(args.handoff, HANDOFF_SHA))
    checked(args.exact_gate, EXACT_GATE_SHA)
    spec = importlib.util.spec_from_file_location('preserved_exact_gate', args.exact_gate)
    exact = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(exact)
    boundaries = boundary_checks(exact)
    norms = [int(value) for value in norm['norms_decimal']]
    require(len(norms) == 27 and len(norm['queries']) == 256, 'fixed panel shape')
    binding = norm['snapshot_binding']
    require(binding['ridge'] == 16 and binding['denominator'] == 2**24
            and binding['source_handoff_sha256'] == HANDOFF_SHA, 'snapshot identity')
    records, query_records = [], []
    counts, reasons = Counter(), Counter()
    old_pairs_hash = hashlib.sha256()
    for i, query in enumerate(norm['queries']):
        require(query['index'] == i, 'query order')
        x = handoff['queries_binary'][i] + [1]
        require(all(type(value) is int and value in (0,1) for value in x), 'binary input')
        xbytes = b''.join(struct.pack('<q', value) for value in x)
        require(sha(xbytes) == query['input_i64le_sha256'], 'query bytes')
        h = sum(value*value for value in x)
        require(h == query['squared_query_norm'], 'query norm')
        logits = handoff['expected_logits_q24'][i]
        require(len(logits) == 27 and all(type(value) is int and abs(value) <= 8*2**24 for value in logits),
                'native logits')
        action = max(range(27), key=lambda j: logits[j])
        require(action == query['proposed'] == handoff['expected_first_argmax'][i], 'first argmax')
        conservative_blockers, original_blockers = [], []
        for competitor in range(27):
            if competitor == action:
                continue
            gap = logits[action]-logits[competitor]
            values = (gap,h,*split(norms[action]),*split(norms[competitor]))
            new = conservative_gate(*values)
            old = exact.gate_u64(*values)
            raw_inequality = (1 <= gap <= 2**28 and 1 <= h <= 128
                              and 2*h*(norms[action]+norms[competitor]) < 256*gap*gap)
            require(old == raw_inequality, 'preserved exact-gate disagreement')
            require(not new or old, 'conservative accepted outside original set')
            failed = refusal_reasons(*values)
            require(new == (not failed), 'refusal reasons disagree')
            old_pairs_hash.update(json.dumps([i,action,competitor,*values,old],separators=(',',':')).encode()+b'\n')
            if not new:
                conservative_blockers.append(competitor)
                reasons.update(failed)
            if not old:
                original_blockers.append(competitor)
            counts['pairs'] += 1
            counts['conservative_accepted_pairs' if new else 'conservative_refused_pairs'] += 1
            counts['original_accepted_pairs' if old else 'original_refused_pairs'] += 1
            counts['lost_pairs'] += int(old and not new)
            records.append(dict(query=i, action=action, competitor=competitor, arguments=list(values),
                conservative=new, original_exact_u64=old, original_inequality=raw_inequality,
                refusal_reasons=failed))
        require(original_blockers == query['blockers']['two_norm'], 'preserved blockers')
        require((not original_blockers) == query['accepted']['two_norm'], 'preserved acceptance')
        counts['queries'] += 1
        counts['conservative_accepted_queries' if not conservative_blockers else 'conservative_refused_queries'] += 1
        counts['original_accepted_queries' if not original_blockers else 'original_refused_queries'] += 1
        query_records.append(dict(index=i, action=action, input_i64le_sha256=query['input_i64le_sha256'],
            conservative_blockers=conservative_blockers, original_blockers=original_blockers,
            conservative=not conservative_blockers, original=not original_blockers))
    require(counts['pairs'] == 6656 and counts['queries'] == 256, 'complete original panel')
    require(old_pairs_hash.hexdigest() == ORIGINAL_PAIRS_SHA, 'original exact input/decision transcript')
    raw_records = b''.join(json.dumps(row,sort_keys=True,separators=(',',':')).encode()+b'\n' for row in records)
    compressed = gzip.compress(raw_records, compresslevel=9, mtime=0)
    require(gzip.decompress(compressed) == raw_records, 'complete record compression roundtrip')
    args.output.mkdir()
    with (args.output/'pairs.jsonl.gz').open('xb') as stream:
        stream.write(compressed)
    base = Path(__file__).resolve().parent
    sources = {}
    for name in ('PROTOCOL.md','predicate.py','coverage.py'):
        raw = (base/name).read_bytes()
        sources[name] = dict(bytes=len(raw),sha256=sha(raw))
    report = dict(schema='hepta.r17.conservative-gate-coverage.v1', passed=True,
        scope='complete previously exposed development panel; no new task or model samples',
        new_model_or_user_samples=0, native_execution_performed=False, sources=sources,
        original_norm_results_sha256=NORM_SHA, original_handoff_sha256=HANDOFF_SHA,
        original_exact_gate_sha256=EXACT_GATE_SHA, original_pairs_sha256=old_pairs_hash.hexdigest(),
        snapshot_sha256=norm['snapshot_sha256'], snapshot_binding=binding,
        counts=dict(counts), refusal_reason_counts=dict(reasons),
        lost_query_indices=[row['index'] for row in query_records if row['original'] and not row['conservative']],
        queries=query_records, boundary_checks=boundaries,
        pair_records=dict(file='pairs.jsonl.gz', rows=len(records), compressed_bytes=len(compressed),
            compressed_sha256=sha(compressed), uncompressed_bytes=len(raw_records), uncompressed_sha256=sha(raw_records)))
    with (args.output/'coverage.json').open('x') as stream:
        json.dump(report,stream,indent=2,sort_keys=True)
        stream.write('\n')
    print(json.dumps(dict(passed=True,counts=dict(counts),refusal_reason_counts=dict(reasons),
                         pair_records=report['pair_records']),sort_keys=True))


if __name__ == '__main__':
    main()
