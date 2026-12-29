"""Per-node recorders; the original 4096-call Recorder is unchanged."""
from modal_recording import Recorder, cost

GENERATE_CALLS = 292
SCORE_CALLS = 9


def generation(retain):
    return Recorder(cost(serialize=97, decode=97, visible_check=97, compose=1),
                    retain, max_calls=512)


def scoring(retain):
    return Recorder(cost(decode=4, visible_check=4), retain, max_calls=16)


def complete(recorder, stage):
    if stage == 'generate':
        expected, calls = cost(serialize=97, decode=97, visible_check=97, compose=1), GENERATE_CALLS
    elif stage == 'score':
        expected, calls = cost(decode=4, visible_check=4), SCORE_CALLS
    else:
        raise ValueError('One predeclared actual node stage')
    original = recorder.record()
    if (recorder.failed or recorder.reserved != expected
            or recorder.returned_work != expected or len(recorder.rows) != calls):
        raise ValueError('Complete actual calls and resource vectors')
    for number, row in enumerate(recorder.rows, 1):
        if (row['id'] != number or any(row.get(k) is not True for k in
                ('reservation_accepted', 'request_retained', 'operator_entered',
                 'returned', 'return_retained'))):
            raise ValueError('Every original request and return precedes this ledger ACK')
    return original


def aggregate(records, stage):
    if type(records) is not tuple or len(records) != 18:
        raise ValueError('Complete ordered 2 by 9 actual node ledgers')
    if stage not in ('generate', 'score'):
        raise ValueError('Fixed stage')
    calls = GENERATE_CALLS if stage == 'generate' else SCORE_CALLS
    expected = (cost(serialize=97, decode=97, visible_check=97, compose=1)
                if stage == 'generate' else cost(decode=4, visible_check=4))
    if any(type(r) is not dict or r.get('failed') is not False
           or len(r.get('rows', ())) != calls or r['reserved'] != expected
           or r['returned_work'] != expected for r in records):
        raise ValueError('No failed, omitted or overlapping original node ledger')
    return {'stage': stage, 'nodes': 18, 'calls': 18 * calls,
            'reserved': {k: 18 * v for k, v in expected.items()},
            'returned_work': {k: 18 * v for k, v in expected.items()},
            'complete_original_ledger_count': len(records),
            'full_originals_retained_in_separate_node_lanes': True,
            'actual_CPU_or_wall_measurement': None}
