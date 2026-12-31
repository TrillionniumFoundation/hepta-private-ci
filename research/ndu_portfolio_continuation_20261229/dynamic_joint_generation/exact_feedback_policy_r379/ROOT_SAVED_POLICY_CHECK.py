"""Independent exact comparisons of saved decisions, not a risk/H/model run."""
from fractions import Fraction
import hashlib
import itertools
import json
from pathlib import Path
import zipfile

ROOT = Path('/workspace/scratch/282018167c22')
HERE = Path(__file__).parent
SOURCE = ROOT / 'ndu_r378_policy_lookup_v1'
ARCHIVE = ROOT / 'ndu_r378_recovered_inputs_v2/ndu_r378_dynamic_full_original.private.zip'


def read_pin(path, count, digest):
    data = path.read_bytes()
    assert len(data) == count and hashlib.sha256(data).hexdigest() == digest, str(path)
    return data


def key(value):
    c, p, b, n = value
    assert c == 0 and len(p) == 4 and all(type(x) is int and x in (0, 1) for x in p)
    assert type(b) is int and type(n) is int and 0 <= b <= 2 and 0 <= n <= 2
    return tuple(p), b, n


def code(action):
    if action == 'STOP':
        return 0
    assert len(action) == 4
    a = tuple(map(Fraction, action))
    assert sorted(a) == [0, 0, 0, 1]
    return a.index(1) + 1


def interval(value):
    lo, hi = map(Fraction, value)
    assert lo <= hi
    return lo, hi


def main():
    read_pin(ARCHIVE, 3195335, '31dd75122aa7452fab40ad2434846f158f960f71d6c17e2bbb1d8efd7a70f3b0')
    with zipfile.ZipFile(ARCHIVE) as z:
        raw = z.read('result/ROWS.part000.jsonl')
    assert len(raw) == 2558691 and hashlib.sha256(raw).hexdigest() == '3ac30e98f6cf29b20a8b1c6e7f9cadb3b8ad73feb42d4e4e6f17482fb8cfd22d'
    order = json.loads(read_pin(SOURCE / 'SAVED_POLICY_ORDER.json', 57024,
        'b5f51e738d0b92fd1ecd4f12f2b1ba78b84499370054038bbe6c0d35883d5402'))
    table = read_pin(SOURCE / 'policy192.bin', 192,
        'f9c09f5e8de54386558b88c4c2cd1fe8aeeaf4b110b23f30dee775eff7dfd6f4')
    expected = [json.loads(line) for line in read_pin(SOURCE / 'PACKED_EXPECTED_256.jsonl', 18148,
        '4fce149f8122967737bd3f1fc28fe0a6d47e7cb91f230b17faffdf206654903e').splitlines()]
    states, backups, case = {}, {}, None
    for row in map(json.loads, raw.splitlines()):
        if row['type'] == 'CASE_START':
            case = row['case']
        elif row['type'] == 'STATE':
            k = case, key(row['state'])
            assert k not in states
            states[k] = row
        elif row['type'] == 'BACKUP' and row['phase'] == 'GRID_OPTIMUM':
            k = case, key(row['state'])
            a = code(row['allocation'])
            assert a not in backups.setdefault(k, {})
            backups[k][a] = row
    domain = {(c, (p, b, n)) for c, h in [('direct_stop', 0), ('two_tick_joint_feedback', 2)]
        for p in itertools.product((0, 1), repeat=4) for b in range(3) for n in range(h + 1)}
    assert set(states) == domain and len(domain) == 192
    records = {x['index']: x for x in order['records']}
    assert set(records) == set(range(192))
    gaps, forced, common_continuations, packed = [], 0, 0, {}
    for (case, state), row in states.items():
        bits, budget, remaining = state
        mask = sum(bits[i] * 2 ** (3 - i) for i in range(4))
        idx = budget * 16 + mask if case == 'direct_stop' else 48 + (3 * budget + remaining) * 16 + mask
        chosen = code(row['chosen'])
        projected = records[idx]
        assert table[idx] == chosen == projected['action_code']
        assert projected['case'] == case and key(projected['state']) == state
        stop = -Fraction(4 - sum(bits), 4)
        assert Fraction(row['stop']) == stop
        word = mask | budget * 16 | remaining * 64
        assert packed.setdefault(word, chosen) == chosen
        if budget == 0 or remaining == 0:
            forced += 1
            assert chosen == 0 and (case, state) not in backups
            for field in ('grid_value', 'selected_with_optimal_continuation', 'fixed_policy_value'):
                assert interval(row[field]) == (stop, stop)
            assert projected['forced'] and projected['strict_separation_lower'] is None
            continue
        saved = backups[(case, state)]
        assert set(saved) == {1, 2, 3, 4}
        candidates = {0: (stop, stop), **{a: interval(r['value']) for a, r in saved.items()}}
        assert interval(row['selected_with_optimal_continuation']) == candidates[chosen]
        assert interval(row['grid_value']) == (max(v[0] for v in candidates.values()), max(v[1] for v in candidates.values()))
        gap = min(candidates[chosen][0] - v[1] for a, v in candidates.items() if a != chosen)
        assert gap > 0 and gap == Fraction(projected['strict_separation_lower']) and not projected['forced']
        gaps.append(gap)
        for action in saved.values():
            assert sum(Fraction(j['p']) for j in action['joint']) == 1
            for atom in action['joint']:
                p, b, n = key(atom['next_state'])
                assert b == budget - 1 and n == remaining - 1
                assert all(p[i] >= bits[i] for i in range(4))
                target = states[(case, (p, b, n))]
                assert interval(atom['continuation']) == interval(target['grid_value'])
                common_continuations += 1
    assert len(gaps) == 64 and forced == 128 and min(gaps) == Fraction(59535, 268435456)
    assert len(packed) == 144 and len(expected) == 256
    for word, row in enumerate(expected):
        assert row['word'] == word
        assert row['action_code'] == packed.get(word, 255)
    result = {'schema': 'r379.root-independent-saved-policy-join.v1', 'passed': True,
        'original_states': 192, 'strict_decisions': 64, 'forced_stop': 128,
        'minimum_separation': str(min(gaps)), 'original_common_optimal_continuation_atoms': common_continuations,
        'packed_valid': 144, 'packed_invalid': 112, 'expected_rows_matched': 256,
        'risk_calls': 0, 'H_inverse_calls': 0, 'model_calls': 0, 'hia_execution_calls': 0,
        'scope': 'Saved rational comparisons and original continuation joins; numerical enclosures and continuum vertex theorem are separate proof premises.'}
    data = (json.dumps(result, indent=2, sort_keys=True) + '\n').encode()
    with (HERE / 'ROOT_SAVED_POLICY_RESULT.json').open('xb') as f:
        assert f.write(data) == len(data)
    print(data.decode(), end='')


if __name__ == '__main__':
    main()
