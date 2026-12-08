"""Bind already observed native rows; perform no LP/model evaluation."""
import hashlib
import json
import math
import pathlib
import struct
import time

ROOT = pathlib.Path(__file__).resolve().parent
WORK = ROOT.parents[1]

def sha(data):
    return hashlib.sha256(data).hexdigest()

def write(name, value):
    with (ROOT / name).open('x') as f:
        json.dump(value, f, indent=2, sort_keys=True, allow_nan=False)
        f.write('\n')

def unpack(text):
    b = bytes.fromhex(text)
    assert len(b) % 8 == 0
    return list(struct.unpack('<' + 'd' * (len(b) // 8), b))

def main():
    start = time.perf_counter()
    binding = json.loads((ROOT / 'PLAN_INPUTS.json').read_bytes())
    assert sha((ROOT / 'PLAN.md').read_bytes()) == binding['plan_sha256']
    for path, meta in binding['files'].items():
        raw = (WORK / path).read_bytes()
        assert len(raw) == meta['bytes'] and sha(raw) == meta['sha256'], path
    base = WORK / 'runtime_wsp/native08-source-recovery/actual-run-20261204-v1'
    model = json.loads((base / 'inputs/BASELINE_MODEL.json').read_bytes())
    n = model['network']
    all_words = [x for row in n['w1'] for x in row] + n['b1']
    all_words += [x for row in n['w2'] for x in row] + n['b2']
    assert len(all_words) == 4324 and all(map(math.isfinite, all_words))
    tensor = (base / 'inputs/base.safetensors').read_bytes()
    header_n = struct.unpack('<Q', tensor[:8])[0]
    header = json.loads(tensor[8:8 + header_n])
    assert header['network.f64']['dtype'] == 'F64'
    assert header['network.f64']['shape'] == [4324]
    assert header['network.f64']['data_offsets'] == [0, 34592]
    assert tensor[8 + header_n:] == struct.pack('<4324d', *all_words)
    editable = list(range(4272, 4320)) + [4323]
    head = [all_words[i] for i in editable]
    assert head == n['w2'][3] + [n['b2'][3]]
    rows = []
    thresholds = set()
    for world, filename in [('0000', '01-audit-0000.json'), ('0032', '02-audit-0032.json')]:
        audit = json.loads((base / 'output' / filename).read_bytes())
        for row in audit['rows']:
            h = unpack(row['hidden_f64_le_hex'])
            scores = unpack(row['baseline_scores_f64_le_hex'])
            assert len(h) == 49 and h[-1] == 1.0 and len(scores) == 6
            assert all(map(math.isfinite, h + scores))
            assert row['legal'][0] and row['legal'][4] and row['legal'][5]
            k = 0
            for i in range(1, 4):
                if row['legal'][i] and scores[i] > scores[k]:
                    k = i
            m = scores[k]
            assert m >= 0
            target = row['candidate_action']
            assert target in (k, 4, 5), (world, row['native_state_index'])
            m_bits = format(struct.unpack('<Q', struct.pack('<d', m))[0], '016x')
            if m < 1:
                thresholds.add(m_bits)
            rows.append({
                'world': world, 'native_state_index': row['native_state_index'],
                'state_sha256': row['state_sha256'], 'target_action': target,
                'baseline_action': row['baseline_action'], 'early_winner': k,
                'm_bits': m_bits, 'm': m, 'hidden_f64_le_hex': row['hidden_f64_le_hex'],
            })
    assert len(rows) == 792
    write('CONSTRAINT_INPUTS.json', {
        'schema': 'hepta.fit53-b49-native-constraint-inputs.v1',
        'plan_sha256': binding['plan_sha256'], 'editable_word_indices': editable,
        'original_head_f64_le_hex': struct.pack('<49d', *head).hex(), 'rows': rows,
    })
    with (ROOT / 'threshold_m_bits.txt').open('x') as f:
        f.write('\n'.join(sorted(thresholds)) + '\n')
    write('INPUT_CONSTRUCTION.json', {
        'elapsed_seconds': time.perf_counter() - start,
        'native_rows': len(rows), 'distinct_native_m_under_1': len(thresholds),
        'source_hashes_verified': True, 'network_payload_byte_exact': True,
        'early_zero_m_exact_tie_rows': sum(r['m'] == 0 and r['target_action'] < 4 for r in rows),
        'early_m_at_least_1_rows': sum(r['m'] >= 1 and r['target_action'] < 4 for r in rows),
        'terminal_m_at_least_1_rows': sum(r['m'] >= 1 and r['target_action'] >= 4 for r in rows),
        'model_evaluations': 0, 'lp_solves': 0,
    })

if __name__ == '__main__':
    main()
