"""Independent exact-rational analysis of saved X/features/logits/labels.

No NumPy, SciPy, candidate imports, LP, forward, codec, score or target sources.
The exact logits are formed separately for all94 classes; margins then subtract
them, independently of the candidate's coefficient-difference implementation.
"""
from fractions import Fraction as F
from pathlib import Path
import ast
import hashlib
import json
import struct
import sys
import time

ROOT = Path(__file__).resolve().parent
DIRECT = Path('/workspace/scratch/29c21622cfa1/repo_audit_text_block_actual_readonly_v2/supplement_v1/originals/strong_direct_T_LP_X.original.npy')
SHARED = DIRECT.with_name('shared_T_LP_X.original.npy')
PINS = {'direct': '966746b85bcc199e2952d8383fdde18d1464e28dde075b095a4ba26523be43e9',
        'shared': 'cee1ae3ea40c359ccc7e100fe0231e82c338322b067d8f2dcbbe50cff78dd3bd'}
EXPECTED_INPUT_SCHEMA = 'ndu.T.saved-Direct-margin-operands.v1'


def digest(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def rational(word):
    if type(word) is not bytes or len(word) != 8:
        raise ValueError('One exact IEEE754 binary64 word')
    bits = int.from_bytes(word, 'little'); e = (bits >> 52) & 2047
    m = bits & ((1 << 52) - 1); sign = -1 if bits >> 63 else 1
    if e == 2047:
        raise ValueError('No nonfinite saved words')
    if e == 0:
        return F(sign * m, 1 << 1074)
    mantissa = sign * ((1 << 52) + m); shift = e - 1075
    return F(mantissa << shift) if shift >= 0 else F(mantissa, 1 << -shift)


def npy(raw):
    if len(raw) != 51272 or raw[:6] != b'\x93NUMPY':
        raise ValueError('Pinned original complete NPY')
    version = tuple(raw[6:8])
    if version == (1, 0):
        width = 2
    elif version in ((2, 0), (3, 0)):
        width = 4
    else:
        raise ValueError('Safe supported NPY header version')
    n = int.from_bytes(raw[8:8+width], 'little'); start = 8 + width; stop = start + n
    if not 0 < n <= 65536 or stop > len(raw):
        raise ValueError('Bounded complete header')
    h = ast.literal_eval(raw[start:stop].decode('utf8' if version == (3, 0) else 'latin1'))
    if h != {'descr': '<f8', 'fortran_order': False, 'shape': (6393,)} or len(raw) - stop != 6393 * 8:
        raise ValueError('Original little-endian contiguous6393 declaration')
    return stop, tuple(raw[j:j+8] for j in range(stop, len(raw), 8))


def qjson(x):
    return {'numerator': str(x.numerator), 'denominator': str(x.denominator)}


def save(path, value):
    b = (json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False) + '\n').encode()
    with path.open('xb') as f:
        f.write(b)
    return digest(b)


def main():
    started = time.monotonic()
    if len(sys.argv) != 2 or len(sys.argv[1]) != 64:
        raise ValueError('Pin actual extracted input SHA on the command line')
    operands_path = ROOT / 'actual_readonly' / 'DIRECT_MARGIN_OPERANDS.json'
    input_raw = operands_path.read_bytes()
    if hashlib.sha256(input_raw).hexdigest() != sys.argv[1]:
        raise ValueError('Exact actual saved operand export required')
    data = json.loads(input_raw)
    if (data['schema'] != EXPECTED_INPUT_SCHEMA or data['original_status'] != 'FAILED'
            or data['original_job'] != '1a2b61ca61a-d253-3a9f9'
            or data['raw_solver_status'] != 0 or data['raw_solver_success'] is not True
            or data['saved_supported'] is not False or data['saved_fallback_to_zero'] is not True
            or data['source_capture']['manifest_sha256'] != '4d1f843aa3c8d257a36f71e400a01e68827b6ab709b8a92894444811ec406b42'):
        raise ValueError('Original result and retained-capture scope')
    original = DIRECT.read_bytes(); shared = SHARED.read_bytes()
    if digest(original) != {'bytes': 51272, 'sha256': PINS['direct']} or digest(shared) != {'bytes': 51272, 'sha256': PINS['shared']}:
        raise ValueError('Both immutable original solver arrays')
    if data['original_X']['npy_sha256'] != PINS['direct']:
        raise ValueError('Operand export and original X binding')
    start, words = npy(original); _, shared_words = npy(shared)
    before = tuple(rational(w) for w in words)
    if not 0 < before[-1] <= 4:
        raise ValueError('Original gamma gate remains unchanged')
    shared_q = tuple(rational(w) for w in shared_words)
    if not all(abs(q) <= 4 for q in shared_q[:6392]) or not 0 < shared_q[-1] <= 4:
        raise ValueError('Shared proposal projection must be exactly identity')
    result_words = list(words); changes = []
    for j, q in enumerate(before[:6392]):
        if q > 4 or q < -4:
            result_words[j] = bytes.fromhex('0000000000001040' if q > 4 else '00000000000010c0')
            changes.append({'index': j, 'slot': j // (94*17), 'class_index': (j//17) % 94,
                            'component': j % 17, 'old_word_le_hex': words[j].hex(),
                            'projected_word_le_hex': result_words[j].hex(),
                            'delta': qjson(rational(result_words[j]) - q)})
    after = tuple(rational(w) for w in result_words)
    if [r['index'] for r in changes] != [4531, 5891] or any(after[j] != 4 or before[j] - 4 != F(3135, 1 << 50) for j in (4531, 5891)):
        raise ValueError('Exact two saved violations, not a chosen new perturbation')
    if not all(abs(q) <= 4 for q in after[:6392]) or result_words[-1] != words[-1]:
        raise ValueError('Closed box and gamma word preserved')
    if any(result_words[j] != words[j] for j in range(6393) if j not in (4531, 5891)):
        raise ValueError('Every other word including signed zero unchanged')
    beta = rational(bytes.fromhex(data['beta_word_le_hex']))
    if beta != 1 or len(data['samples']) != 2 or len(data['constraint_labels']) != 744:
        raise ValueError('Frozen beta and complete two-sample constraint domain')
    prepared = []; expected = []
    for sid, s in enumerate(data['samples']):
        fw = bytes.fromhex(s['feature_words_le_hex']); lw = bytes.fromhex(s['selected_logits_le_hex'])
        if len(fw) != 128 or len(lw) != 4*94*8 or s['sample_id'] != sid or s['ordinal'] != sid or s['path'] != []:
            raise ValueError('Exact two actual root feature/logit shapes')
        if hashlib.sha256(fw).hexdigest() != s['feature_original_array']['raw_F64_sha256'] or hashlib.sha256(lw).hexdigest() != s['selected_logits_raw_sha256']:
            raise ValueError('Raw saved numeric word identities')
        f = tuple(rational(fw[j:j+8]) for j in range(0, len(fw), 8)) + (F(1),)
        if not all(abs(x) <= 1 + F(1, 1 << 24) for x in f):
            raise ValueError('Actual original LP feature-bound premise')
        l = tuple(rational(lw[j:j+8]) for j in range(0, len(lw), 8))
        pos = s['selected_positions']; targets = s['selected_label_bytes']
        if len(pos) != 4 or len(targets) != 4 or len(set(pos)) != 4 or pos != sorted(pos):
            raise ValueError('Original distinct ordered four slots')
        if any(type(o) is not int or not 0 <= o < 64 for o in pos) or any(type(t) is not int or not 33 <= t < 127 for t in targets):
            raise ValueError('Original slot/ASCII domain')
        raw_logits = []; new_logits = []
        for slot in range(4):
            for c in range(94):
                at = (slot * 94 + c) * 17
                raw_logits.append(l[slot*94+c] + beta * sum((before[at+j]*f[j] for j in range(17)), F()))
                new_logits.append(l[slot*94+c] + beta * sum((after[at+j]*f[j] for j in range(17)), F()))
            expected.extend([sid, slot, pos[slot], targets[slot]-33, c] for c in range(94) if c != targets[slot]-33)
        prepared.append((f, l, tuple(raw_logits), tuple(new_logits)))
    if data['constraint_labels'] != expected:
        raise ValueError('Every original constraint, in original order, with none omitted')
    rows = []
    for number, (sid, slot, off, t, c) in enumerate(expected):
        f, l, old_l, new_l = prepared[sid]
        raw_margin = old_l[slot*94+t] - old_l[slot*94+c]
        new_margin = new_l[slot*94+t] - new_l[slot*94+c]
        change = new_margin - raw_margin
        it = (slot*94+t)*17; ic = (slot*94+c)*17
        delta = beta * sum((f[j] * ((after[it+j]-before[it+j]) - (after[ic+j]-before[ic+j])) for j in range(17)), F())
        bound = abs(beta) * sum((abs(f[j]) * (abs(after[it+j]-before[it+j]) + abs(after[ic+j]-before[ic+j])) for j in range(17)), F())
        if change != delta or abs(change) > bound or bound > F(3135,1<<50)*abs(f[9]):
            raise ValueError('Exact affine perturbation identity/triangle/single-slot bound')
        coefficient_margin = l[slot*94+t] - l[slot*94+c] + beta*sum(((after[it+j]-after[ic+j])*f[j] for j in range(17)), F())
        if coefficient_margin != new_margin:
            raise ValueError('Independent per-class and difference-of-columns references disagree')
        rows.append({'index': number, 'constraint': [sid, slot, off, t, c],
                     'before': str(raw_margin), 'after': str(new_margin),
                     'change': str(change), 'absolute_perturbation_bound': str(bound)})
    before_values = [F(r['before']) for r in rows]; after_values = [F(r['after']) for r in rows]
    min_before = min(before_values); min_after = min(after_values)
    max_bound = max(F(r['absolute_perturbation_bound']) for r in rows)
    max_change = max(abs(F(r['change'])) for r in rows)
    out = ROOT / 'exact_analysis_v1'; out.mkdir(exist_ok=False)
    projected_npy = original[:start] + b''.join(result_words)
    with (out / 'strong_direct_T_LP_X.projected.npy').open('xb') as f:
        f.write(projected_npy)
    rows_pin = save(out / 'ALL_744_EXACT_MARGINS.json', {'rows': rows})
    result = {'schema': 'ndu.T.Direct-saved-word-box-projection.analysis.v1',
              'analysis_completed': True,
              'input': {'path': str(operands_path), **digest(input_raw)},
              'original_X': {'path': str(DIRECT), **digest(original)},
              'projected_X': {'file': 'strong_direct_T_LP_X.projected.npy', **digest(projected_npy)},
              'shared_X': {'path': str(SHARED), **digest(shared)},
              'shared_projection_changes': 0, 'shared_unchanged_all_6393_words': True,
              'direct_projection_changes': changes, 'constraint_count': 744,
              'independent_class_logits_per_parameter_version': 752,
              'exact_margin_min_before': qjson(min_before),
              'exact_margin_min_after': qjson(min_after),
              'min_before_indices': [i for i,x in enumerate(before_values) if x == min_before],
              'min_after_indices': [i for i,x in enumerate(after_values) if x == min_after],
              'maximum_absolute_margin_change': qjson(max_change),
              'maximum_constraint_perturbation_bound': qjson(max_bound),
              'generic_single_slot_bound': qjson(F(3135,1<<50)*(1+F(1,1<<24))),
              'every_exact_perturbation_identity_and_bound_passed': True,
              'exact_constraints_unchanged': sum(F(r['change']) == 0 for r in rows),
              'all744_projected_margins_strictly_positive': min_after > 0,
              'all744_raw_unboxed_margins_strictly_positive': min_before > 0,
              'post_projection_closed_box': True, 'gamma_word_unchanged': True,
              'minimum_margin_exceeds_maximum_perturbation_bound': min_before > max_bound,
              'all_margin_rows': rows_pin,
              'original_science_status': 'FAILED', 'original_Direct_zero_fallback_unchanged': True,
              'new_solver_forward_codec_score_native_target_source_calls': 0,
              'new_owner_constructed': False, 'projected_hard_payload_or_quality_claimed': False,
              'accepted_for_deployment': False,
              'scope': 'Exact real affine expressions of the saved F64 words only; future complete actual T/codec/objective gates remain required',
              'wall_seconds': time.monotonic()-started}
    if DIRECT.read_bytes() != original or SHARED.read_bytes() != shared:
        raise ValueError('Original solver arrays changed during read-only arithmetic')
    result_pin = save(out / 'RESULT.json', result)
    files = {p.name: digest(p.read_bytes()) for p in out.iterdir() if p.is_file()}
    save(out / 'FILE_MANIFEST.json', {'files': files})
    print(json.dumps({'result': result_pin, 'analysis_completed': True,
                      'projected_proposal_exact_margin_gate_passed': min_after > 0,
                      'min_before': str(min_before), 'min_after': str(min_after),
                      'max_bound': str(max_bound), 'changed_words': len(changes),
                      'new_scientific_calls': 0}, sort_keys=True))


if __name__ == '__main__':
    main()
