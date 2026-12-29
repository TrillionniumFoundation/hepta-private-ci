"""Static adapter for a previously root-admitted J1 Retained instance.

Call only after the separate frozen reader has an actual root-admitted PASS.
This adapter imports no producer, does not run the saved reader, and opens no
target, native, encoder, codec, checkpoint or scientific source. It copies
fields from eight already-retained inert records into one small private input.
The caller persists the returned JSON and its actual pin in the root workflow.
"""
from fractions import Fraction as F
import hashlib
import struct
from bound_core import (PROFILE, PRODUCER_SOURCE, PRODUCER_JOB, RECORDS, ARCHIVE,
    ARCHIVE_REPORT, reader_admission, ratio, need, word)

RUN = '88b10199715bf91c20cf622ccb998d6b1f84f0577327998296633980f4e8af96'
FEES = ('common_sunk', 'terminal_emit', 'one_joint_physical_refine',
    'terminal_paid', 'outside_paid', 'stop_total', 'paid_total')


def fword(value):
    need(type(value) is float, 'An actual saved F64, not a recalculated scalar')
    result = struct.pack('>d', value).hex()
    word(result)
    return result


def decoded_text(value):
    need(type(value) is tuple and len(value) == 3 and value[0] is True
        and type(value[1]) is tuple and type(value[2]) is str and len(value[2]) <= 128
        and len(value[1]) <= 63
        and all(type(x) is int and 0 <= x <= 255 for x in value[1]),
        'Already-saved successful text decoder return')
    raw = bytes(value[1])
    raw.decode('utf8', 'strict')
    return raw


def extract(ret, actual_reader_admission):
    """Return minimal input; never sets root-admission flags on the caller's behalf."""
    reader_admission(actual_reader_admission)
    need(ret.identity == RUN, 'The exact admitted original producer run')
    selected, descriptors = {}, {}
    for role, (label, phase) in RECORDS.items():
        candidates = [s for s in ret.series(label)
            if phase is None or ret.entries[s]['phase'] == phase]
        if role in ('stop_bundle', 'stop_hard'):
            need(len(candidates) == 3, 'Original Stop/minus/plus record inventory')
            candidates = candidates[:1]
        need(len(candidates) == 1, 'One complete retained record for ' + role)
        seq = candidates[0]
        selected[role] = ret.value(seq)
        descriptors[role] = dict(ret.entries[seq])

    public = selected['observed_public']['public']
    packet = public['packets'][0]
    observed = packet['memories'][0]['raw']
    need(type(observed) is bytes and len(observed) <= 63,
        'Original already-saved row0 observed text')
    observed.decode('utf8', 'strict')
    bundle, hard, target_release, objective = (selected[k] for k in
        ('stop_bundle', 'stop_hard', 'target_release', 'hard_objective'))
    need(bundle['key'] == hard['key'] == ('stop',)
        and bundle['endpoint'] == hard['endpoint'] == target_release['endpoint']
        == objective['endpoint'] == 'before', 'One original before Stop branch')
    stop = decoded_text(bundle['emitted']['decoded'][0])
    need(bundle['emitted']['payloads'][0] == stop,
        'Original actual Stop text payload, not a regenerated text')
    target = decoded_text(target_release['value']['targets'][0][0])
    ret.check_ack(hard['bundle_receipt'], 'j1.complete_bundle', 'before_emit')
    ret.check_ack(hard['target_release_receipt'], 'j1.target_cache.return', 'before_closed')
    need(hard['bundle_receipt']['sequence'] == descriptors['stop_bundle']['sequence']
        and hard['target_release_receipt']['sequence'] == descriptors['target_release']['sequence'],
        'Minimal hard source maps to these exact original retained objects')
    qs = hard['hard_return']['per_modality']
    need(type(qs) is tuple and len(qs) == 4 and all(type(q) is F for q in qs),
        'Original exact four Stop payoffs')
    fees, step = selected['fixed_fees'], objective['C0']
    need(type(step['primal']) is dict, 'J1 dictionary native primal ABI')
    primal = step['primal']
    law_words = {'q_word': fword(step['complement']),
        'p_word': fword(step['probability_plus'])}
    for key in ('maximum_weight', 'scaled_total_weight',
                'normalized_weight_minus', 'normalized_weight_plus'):
        law_words[key + '_word'] = fword(primal[key])
    bodies = {'observed': observed, 'stop': stop, 'target': target}
    origin = {'schema': PROFILE + '.extraction', 'producer_archive': dict(ARCHIVE),
        'producer_archive_report': dict(ARCHIVE_REPORT),
        'reader_admission': dict(actual_reader_admission),
        'source_records': descriptors,
        'body_pins': {name: {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}
            for name, raw in bodies.items()}}
    return {'schema': PROFILE + '.input', 'producer_source': PRODUCER_SOURCE,
        'producer_job': PRODUCER_JOB,
        'fixed_identities': {'packet': packet['identity'],
            'preference': selected['fixed_preference']['identity'],
            'hard_definition': selected['hard_definition']['identity'],
            'parent': objective['parent_identity'], 'law': objective['law_identity']},
        'texts': {name + '_utf8_hex': raw.hex() for name, raw in bodies.items()},
        'stop_qualities': [ratio(q) for q in qs],
        'stop_exact': ratio(objective['stop_exact']), 'stop_word': fword(objective['stop_J']),
        'fees': {'identity': fees['identity'], **{name: ratio(fees[name]) for name in FEES}},
        'native_law_words': law_words, 'native_binding': dict(step['binding']['native_binding']),
        'original_extraction': origin}
