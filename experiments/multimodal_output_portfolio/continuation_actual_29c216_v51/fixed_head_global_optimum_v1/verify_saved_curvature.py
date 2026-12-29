"""Exact finite curvature calculation on pinned saved A originals.

No producer module, fresh oracle, transcendental function, codec, or model is
called. The existing independent-reader result is an explicit premise.
"""
import hashlib
import json
import os
import struct
from fractions import Fraction as F
from pathlib import Path

HERE = Path(__file__).resolve().parent
PINS = {
    'BEFORE.original.json': (22143, '2f71388b73f5705b2bd9c851a42c01499158b78288323803bcdb7940290c5ede'),
    'CONTROL.original.json': (37188, 'd25268f86f2efaae10ad34674962b841e4c9913432ebcfa117c1632c066276b4'),
    'INPUT_BINDING.json': (6039, 'f430449017a27810806eddd554825500bdff7e3665c33040a4ef81e825c3109f'),
    'INTERVAL_ADJOINT.json': (29570, '46b8c62fe8290013debbe226df53fec6a70fb2833416bdbd11220ca1832def84'),
    'PROPOSAL.json': (74911, 'ba7f6b82daa77d2a5e15a7cee120c103fc1b3e57a5063b7d96c4f30e8f0a9891'),
    'RESULT.json': (14479, '5f59aa078843a7243bb1544a24ebbc4f7030ebc8bc2271890ab8c16c1542db16'),
    'ARTIFACT_INDEX.json': (3727, '088800fa1ea1e0622ae7a9ef18e14f6aab9c1cb0184ff7a2ffa65479faa3c284'),
    'ROOT_COMPLETE_ADMISSION.json': (1756, '4d852424446ac654c54e44748bbd4929de6398415fcd789491ee499f9a18023b'),
    'READ_RESULT.json': (2127, '518d764a809ffebc6480d60b71f2059b53d59b21c52d249d69b82d99e679175a'),
}
HEAD_SOURCE = 'ec4b07840044aa3c9a02f0e73f6dee4c330956829c79e82778478be41153d119'


def unique(items):
    result = {}
    for k, v in items:
        if k in result:
            raise ValueError('duplicate JSON key')
        result[k] = v
    return result


def pair(x):
    return [str(x.numerator), str(x.denominator)]


def word(x):
    assert type(x) is str and len(x) == 16 and x == x.lower()
    raw = bytes.fromhex(x)
    assert raw.hex() == x and len(raw) == 8
    # Fraction.from_float returns the exact binary64 rational, not a decimal.
    y = struct.unpack('<d', raw)[0]
    return F.from_float(y)


def fraction(x):
    assert type(x) is dict and set(x) == {'fraction'}
    n, d = x['fraction']
    assert type(n) is str and type(d) is str and int(d) > 0
    y = F(int(n), int(d))
    assert pair(y) == [n, d]
    return y


def interval(x):
    assert set(x) == {'dyadic192'} and len(x['dyadic192']) == 2
    a, b = (F(int(t, 16), 1 << 192) for t in x['dyadic192'])
    assert a <= b
    return a, b


def pin(x):
    return {'bytes': len(x), 'sha256': hashlib.sha256(x).hexdigest()}


def emit(path, obj):
    raw = (json.dumps(obj, ensure_ascii=False, sort_keys=True, indent=2) + '\n').encode()
    assert len(raw) < 262144
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, 'wb') as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())
    dfd = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(dfd)
    finally:
        os.close(dfd)
    return pin(raw)


def main():
    data, readset = {}, {}
    for name, (size, digest) in PINS.items():
        raw = (HERE / 'inputs' / name).read_bytes()
        assert pin(raw) == {'bytes': size, 'sha256': digest}
        readset[name] = pin(raw)
        data[name] = json.loads(raw, object_pairs_hook=unique)
    b, c = data['BEFORE.original.json'], data['CONTROL.original.json']
    ix, rr, root = (data[n] for n in ('ARTIFACT_INDEX.json', 'READ_RESULT.json', 'ROOT_COMPLETE_ADMISSION.json'))
    result, proposal, binding, adj = (data[n] for n in ('RESULT.json', 'PROPOSAL.json', 'INPUT_BINDING.json', 'INTERVAL_ADJOINT.json'))
    for n in ('BEFORE.original.json', 'CONTROL.original.json', 'INPUT_BINDING.json', 'INTERVAL_ADJOINT.json', 'PROPOSAL.json', 'RESULT.json'):
        assert ix['files'][n] == readset[n]
    assert rr['passed'] is True and root['passed'] is True
    assert rr['complete_65_node_gradient_and_94_owner_words_checked'] is True
    assert rr['producer_source_manifest_sha256'] == HEAD_SOURCE
    assert rr['producer_index'] == root['original_index'] == readset['ARTIFACT_INDEX.json']
    assert rr['producer_result'] == root['original_result'] == readset['RESULT.json']
    assert root['reader_result'] == readset['READ_RESULT.json']
    assert root['reader_checks'] == rr['checks_completed'] == 11788
    assert root['independent_saved_reader_passed'] is True
    assert root['whole_parameter_global_optimality'] is False  # preserved historical record
    assert result['calculation_completed'] is True and result['proposal_gate_pass'] is True
    assert result['before_oracle']['owner'] == binding['new_head_owner']
    assert result['after_oracle']['owner'] == proposal['candidate_owner']
    before_owner, after_owner = result['before_oracle']['owner'], proposal['candidate_owner']
    expected_keys = ['output_law_bias_ascii_' + str(i) for i in range(33, 127)]
    for owner in (before_owner, after_owner):
        assert owner['parameter_keys'] == expected_keys
        assert owner['head_source_manifest_sha256'] == HEAD_SOURCE
        assert owner['base_endpoint_sha256'] == readset['BEFORE.original.json']['sha256']
        assert len(owner['bias_f64_le']) == 94
    before_words, after_words = (list(map(word, o['bias_f64_le'])) for o in (before_owner, after_owner))
    assert all(x == 0 for x in before_words)
    assert all(abs(x) <= F(1, 16) for x in after_words)
    assert after_words[105 - 33] == -F(1, 16) and after_words[97 - 33] == F(1, 16)
    assert all(x == 0 for i, x in enumerate(after_words) if i not in (105 - 33, 97 - 33))
    assert b['a_definition'] == 'exact_one_plus_rho' and b['support_size'] == 2 and b['terminal_mode'] == 'law5'
    assert c['input_sha256'] == readset['BEFORE.original.json']['sha256']
    assert c['head_source_manifest_sha256'] == HEAD_SOURCE
    assert len(b['rows']) == len(c['public_rows']) == 2
    rows, terminals, events = [], [], []
    for ri, (row, public) in enumerate(zip(b['rows'], c['public_rows'])):
        assert row['packet_id'] == public['packet_id']
        assert len(row['terminals']) == len(public['nodes']) == 9 and len(row['events']) == 4
        bounds = []
        for ti, (node, pub) in enumerate(zip(row['terminals'], public['nodes'])):
            assert node['key'] == pub['key'] and node['support_ascii'] == [105, 97]
            assert len(pub['logit_f64_le']) == 94
            assert node['logit_f64_le'] == [pub['logit_f64_le'][i - 33] for i in (105, 97)]
            h = [list(map(fraction, v)) for v in node['payoffs']]
            assert len(h) == 2 and all(len(v) == 5 and all(0 <= x <= 1 for x in v) for v in h)
            assert all(v[0] == (sum(v[1:], F(0)) / 4 + min(v[1:])) / 2 for v in h)
            gap = h[0][0] - h[1][0]
            lt, mt = abs(gap) / 4, abs(gap) / 10
            bounds.append((lt, mt))
            terminals.append({'row': ri, 'key': node['key'], 'gap': pair(gap), 'L': pair(lt), 'M': pair(mt)})
        fees = row['fees']
        assert 0 <= fraction(fees['stop']) <= F(1, 4)
        assert all(0 <= fraction(x) <= F(1, 4) for x in fees['terminal'])
        action_bounds = [bounds[0]]
        for mi, event in enumerate(row['events']):
            assert event['mode'] == mi
            r0, r1 = map(word, event['raw_weight_f64_le'])
            xm, xp = map(word, event['increment_f64_le'])
            rho, kappa, amp = (word(event[k + '_f64_le']) for k in ('rho', 'kappa', 'amplitude'))
            a, s = 1 + rho, xp - xm
            p0, p1 = r0 / (r0 + r1), r1 / (r0 + r1)
            assert r0 > 0 and r1 > 0 and a >= 1 and kappa >= 0 and 0 <= amp <= F(1, 4) and s > 0
            margin = min(p0, p1) - 4 * amp / (5 * s)
            assert margin > 0
            children = bounds[1 + 2 * mi:3 + 2 * mi]
            lc, mc = max(x[0] for x in children), max(x[1] for x in children)
            ly = lc / a
            my = mc / a + 8 * amp * lc * lc / (a * s * s) + 6 * kappa * ly * ly / a
            action_bounds.append((ly, my))
            events.append({'row': ri, 'mode': mi, 'a': pair(a), 'kappa': pair(kappa), 'A': pair(amp), 's': pair(s),
                'p': [pair(p0), pair(p1)], 'positive_coordinate_margin': pair(margin),
                'child_L': pair(lc), 'child_M': pair(mc), 'L': pair(ly), 'M': pair(my)})
        lr = max(x[0] for x in action_bounds)
        mr = max(x[1] for x in action_bounds) + 4 * lr * lr
        rows.append((lr, mr))
    lr = max(x[0] for x in rows)
    mr = max(x[1] for x in rows) + 4 * lr * lr
    assert adj['exact_real_gradient_enclosed_under_registered_input_source_assumptions'] is True
    assert len(adj['gradient']) == 94 and len(adj['records']) == 65
    grads = list(map(interval, adj['gradient']))
    gm, gp = grads[105 - 33]
    h_m, h_p = grads[97 - 33]
    assert gm + h_m <= 0 <= gp + h_p
    assert all(lo <= 0 <= hi for i, (lo, hi) in enumerate(grads) if i not in (64, 72))
    upper, lower = gp + mr / 8, gm - mr / 8
    alpha = -upper
    out = {
        'schema': 'ndu.fixed-two-atom-head.global-curvature.saved-fraction.v1',
        'readset': readset, 'source': pin(Path(__file__).read_bytes()),
        'premise': 'Original saved reader verified the zero-owner 65-node exact-real adjoint; this program checks saved rational curvature and joins only.',
        'terminal_bounds': terminals, 'C0_bounds': events,
        'row_bounds': [{'L': pair(l), 'M': pair(m)} for l, m in rows],
        'root_L': pair(lr), 'root_M': pair(mr), 'interval': [pair(-F(1, 8)), pair(F(1, 8))],
        'gradient_at_zero': [pair(gm), pair(gp)], 'global_F_prime_enclosure': [pair(lower), pair(upper)],
        'strict_decrease_margin': pair(alpha),
        'decision': 'STRICTLY_DECREASING_GLOBAL_BOX_OPTIMUM' if alpha > 0 else 'INCONCLUSIVE',
        'candidate_contrast': pair(after_words[72] - after_words[64]),
        'candidate_is_continuous_and_binary64_box_global_optimizer': alpha > 0,
        'optimizer_set_free_coordinates': 92 if alpha > 0 else None,
        'zero_to_candidate_gain_lower_bound': pair(alpha / 8) if alpha > 0 else None,
        'scope': 'Fixed two observations, 18 fixed two-atom supports, fixed other parameters; exact-word-real J_raw, |beta|_infinity <= 1/16.',
        'ordinary_codec_hard_gate_result': None, 'new_oracle_or_grid_calls': 0,
        'new_model_native_codec_or_target_calls': 0, 'transcendental_calls': 0,
        'independent_reader_reexecuted': False, 'historical_originals_changed': False,
        'display_only': {'root_L': float(lr), 'root_M': float(mr), 'g105_upper': float(gp), 'global_derivative_upper': float(upper), 'margin': float(alpha)},
    }
    saved = emit(HERE / 'SAVED_CURVATURE_RESULT.json', out)
    print(json.dumps({'output': saved, 'decision': out['decision'], 'root_M': pair(mr), 'global_derivative_upper': pair(upper), 'display_only': out['display_only']}, sort_keys=True))


if __name__ == '__main__':
    main()
