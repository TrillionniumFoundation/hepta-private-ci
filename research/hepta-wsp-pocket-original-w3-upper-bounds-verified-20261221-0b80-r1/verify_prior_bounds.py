"""Independently verify old R7 exact upper bounds; never solve a new bound.

All certificate comparisons are integer/Fraction comparisons. No NumPy, Torch,
SVD, optimizer, model, encoder, ACT or PRICE forward is executed. The fixed H
and parent/latest effective words belong to the ORIGINAL capture/R7 epoch.
"""
from pathlib import Path
from fractions import Fraction
import argparse
import hashlib
import json
import os
import resource
import signal
import stat
import struct
import sys
import time
import traceback


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def jb(x):
    return (json.dumps(x, sort_keys=True, separators=(',', ':'), allow_nan=False) + '\n').encode()


def fraction(x):
    return Fraction(int(x['numerator_hex'], 16), int(x['denominator_hex'], 16))


def fj(x):
    return {'numerator_hex': hex(x.numerator), 'denominator_hex': hex(x.denominator),
            'display_float': float(x)}


def read_pin(path, expected, size=None):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
    try:
        before = os.fstat(fd)
        assert stat.S_ISREG(before.st_mode) and before.st_nlink == 1
        assert before.st_size <= 4 * 1024 ** 2
        with os.fdopen(os.dup(fd), 'rb') as f:
            raw = f.read(4 * 1024 ** 2 + 1)
        after = os.fstat(fd)
        assert all(getattr(before, k) == getattr(after, k) for k in
                   ('st_ino', 'st_dev', 'st_size', 'st_mtime_ns', 'st_ctime_ns'))
    finally:
        os.close(fd)
    assert len(raw) == before.st_size and sha(raw) == expected
    if size is not None:
        assert len(raw) == size
    return raw


def scaled_f32(raw):
    assert len(raw) % 4 == 0
    result = []
    for (word,) in struct.iter_unpack('<I', raw):
        exponent, mantissa = (word >> 23) & 255, word & 0x7fffff
        assert exponent != 255
        value = mantissa if exponent == 0 else ((1 << 23) | mantissa) << (exponent - 1)
        result.append(-value if word >> 31 else value)
    return result


def verify(p, counts):
    input_root = Path(p['input_root'])
    raw_manifest = read_pin(input_root / 'INPUT_MANIFEST.json', p['input_manifest_sha256'])
    manifest = json.loads(raw_manifest)
    assert manifest['epoch'] == 'ORIGINAL_CAPTURE_AND_R7_STORED_EFFECTIVE_WORDS'
    assert manifest['status'] == 'BYTE_COPY_COMPLETE_NO_LINEAR_ALGEBRA'
    files = {}
    for rec in manifest['files']:
        rel = Path(rec['path'])
        assert not rel.is_absolute() and '..' not in rel.parts and rec['path'] not in files
        files[rec['path']] = read_pin(input_root / rel, rec['sha256'], rec['bytes'])
        counts['verified_input_files'] += 1
        counts['verified_input_bytes'] += len(files[rec['path']])
    assert counts['verified_input_files'] == p['input_files']
    assert counts['verified_input_bytes'] == p['input_bytes']
    rows = json.loads(files['ROW_INDEX.json'])
    assert len(rows) == 72 and manifest['shape'] == [72, 7, 768]
    Hraw = files['original72_H.f32le']
    assert len(Hraw) == 72 * 7 * 768 * 4
    for i, row in enumerate(rows):
        assert row['index'] == i and row['kind'] == ('PRICE' if i < 32 else 'ACT')
        assert row['legal_options'] == list(range(7))
        hraw = Hraw[i * 21504:(i + 1) * 21504]
        assert sha(hraw) == row['hidden_sha256']
        receipt = json.loads(files[f'receipts/{i:03d}_receipt.json'])
        assert receipt['row_id'] == row['row_id'] and receipt['input_id'] == row['input_id']
        if i < 32:
            assert row['target_class'] == receipt['target_class']
    assert sha(files['EXACT_IDEAL_BUDGET.original.json']) == p['old_budget_sha256']
    budget = json.loads(files['EXACT_IDEAL_BUDGET.original.json'])
    norms, deltas = {}, {}
    for name, length in [('scorer.1', 768 * 768), ('scorer.3', 768), ('act_head.2', 2 * 256)]:
        parent = scaled_f32(files['parent/' + name + '.f32le'])
        latest = scaled_f32(files['latest/' + name + '.f32le'])
        assert len(parent) == len(latest) == length
        norms[name] = Fraction(sum(x * x for x in parent), 1 << 298)
        deltas[name] = Fraction(sum((x - y) ** 2 for x, y in zip(parent, latest)), 1 << 298)
        assert norms[name] == fraction(budget['parent_squared'][name])
        assert deltas[name] == fraction(budget['latest_delta_squared'][name])
        counts['full_layer_budget_checks'] += 1
        del parent, latest
    fixed = ('scorer.1', 'act_head.2')
    assert all(deltas[n] <= norms[n] / 40000 for n in fixed)
    layer_r2 = norms['scorer.3'] / 40000
    global_r2 = sum(norms.values()) / 160000 - sum(deltas[n] for n in fixed)
    radius2 = min(layer_r2, global_r2)
    assert global_r2 >= 0 and radius2 > 0
    assert layer_r2 == fraction(budget['per_layer_radius_squared'])
    assert global_r2 == fraction(budget['global_remaining_radius_squared'])
    assert radius2 == fraction(budget['nominal_radius_squared'])
    assert radius2 * Fraction(1023, 1024) ** 2 == fraction(budget['construction_radius_squared'])
    assert deltas['scorer.3'] <= radius2
    old = json.loads(read_pin(p['old_bounds_path'], p['old_bounds_sha256']))
    baseline = json.loads(read_pin(p['baseline_path'], p['baseline_sha256']))
    assert len(old) == 32
    correct = baseline['train32_metrics']['per_row_correct']
    assert len(correct) == 32 and sum(correct) == baseline['train32_metrics']['correct']
    parent = scaled_f32(files['parent/scorer.3.f32le'])
    evidence, ruled_out, parent_ideal_correct = [], [], []
    for i, rec in enumerate(old):
        y = rows[i]['target_class']
        assert rec['row'] == i and rec['target'] == y
        hidden = scaled_f32(Hraw[i * 21504:(i + 1) * 21504])
        opts = [hidden[k * 768:(k + 1) * 768] for k in range(7)]
        expected_competitors = [k for k in range(7) if k != y]
        assert [pair['competitor'] for pair in rec['pairs']] == expected_competitors
        impossible, parent_correct = False, True
        witness = None
        for pair in rec['pairs']:
            k = pair['competitor']
            d = [a - b for a, b in zip(opts[y], opts[k])]
            margin = Fraction(sum(a * b for a, b in zip(parent, d)), 1 << 298)
            d2 = Fraction(sum(x * x for x in d), 1 << 298)
            assert margin == fraction(pair['parent_margin'])
            upper = fraction(pair['upper'])
            upward_sqrt = upper - margin
            square = radius2 * d2
            assert upward_sqrt >= 0 and upward_sqrt ** 2 >= square
            eps = Fraction(1, 1 << 128)
            # Check the saved 128-fractional-bit ceil-sqrt without computing a new sqrt.
            assert (upward_sqrt / eps).denominator == 1
            assert upward_sqrt == 0 and square == 0 or (upward_sqrt - eps) ** 2 < square
            negative = upper < 0
            tie_loses = upper == 0 and k < y
            assert pair['strictly_unreachable_pair'] == negative
            assert pair['target_tie_loses_to_lower_index'] == tie_loses
            impossible = impossible or negative or tie_loses
            parent_correct = parent_correct and (margin > 0 or margin == 0 and y < k)
            if negative or tie_loses:
                if witness is None or upper < fraction(witness['upper']):
                    witness = pair
            counts['exact_saved_pair_checks'] += 1
        assert rec['ideal_classification_impossible'] == impossible
        if impossible:
            ruled_out.append(i)
        if parent_correct:
            parent_ideal_correct.append(i)
        evidence.append({'row': i, 'row_id': rows[i]['row_id'], 'target': y,
                         'original_unmerged_baseline_correct': correct[i],
                         'old_upper_bound_excludes_ideal_correction': impossible,
                         'parent_ideal_correct': parent_correct, 'old_witness': witness})
    wrong = [i for i, x in enumerate(correct) if not x]
    all_wrong_covered = set(wrong).issubset(ruled_out)
    assert counts['exact_saved_pair_checks'] == 192
    assert 'numpy' not in sys.modules and 'torch' not in sys.modules
    return {'status': 'EXISTING_EXACT_UPPER_BOUNDS_INDEPENDENTLY_VERIFIED',
            'original_wrong_rows': wrong, 'ruled_out_rows': ruled_out,
            'original_correct_rows': [i for i, x in enumerate(correct) if x],
            'parent_ideal_correct_rows': parent_ideal_correct,
            'all_original_wrong_rows_covered': all_wrong_covered,
            'ideal_correct_count_upper_bound': 32 - len(ruled_out),
            'nominal_radius_squared': fj(radius2),
            'latest_is_inside_same_ball': True,
            'any_exact_linear_latest_protection_is_nonempty_by_latest_witness': True,
            'decision': 'PRUNE_PAIRWISE_SVD_NO_INCREMENTAL_CORRECTION_POSSIBLE' if all_wrong_covered else 'REVIEW_UNCOVERED_ROWS_NO_AUTOMATIC_SOLVE',
            'scope': 'Fixed ORIGINAL capture H, ideal real merged W3, original parent-centred full norm budget. Not all unmerged F32 factor realizations, W1 edits, new inputs or production profitability.',
            'rows': evidence}


def main():
    ap = argparse.ArgumentParser()
    for name in ('protocol', 'protocol-sha', 'source-sha', 'out'):
        ap.add_argument('--' + name, required=True)
    a = ap.parse_args()
    pr = read_pin(a.protocol, a.protocol_sha)
    p = json.loads(pr)
    assert p['status'] == 'FROZEN_SAVED_CERTIFICATE_REVIEW'
    assert sha(Path(__file__).read_bytes()) == a.source_sha == p['source_sha256']
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    assert p['budgets']['memory_max_bytes'] == 512 * 1024 ** 2
    assert p['budgets']['result_bytes'] == 512 * 1024
    resource.setrlimit(resource.RLIMIT_AS, (512 * 1024 ** 2, 512 * 1024 ** 2))
    resource.setrlimit(resource.RLIMIT_FSIZE, (512 * 1024, 512 * 1024))
    resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))
    resource.setrlimit(resource.RLIMIT_CPU, (60, 61))
    signal.signal(signal.SIGALRM, lambda s, f: (_ for _ in ()).throw(TimeoutError('WALL_90')))
    signal.alarm(90)
    out = Path(a.out)
    out.mkdir(mode=0o700, exist_ok=False)
    start, cpu = time.monotonic(), time.process_time()
    counts = {'verified_input_files': 0, 'verified_input_bytes': 0, 'full_layer_budget_checks': 0,
              'exact_saved_pair_checks': 0, 'new_bound_solutions': 0, 'new_SVD': 0,
              'new_forward': 0, 'new_encoder': 0, 'new_fit': 0, 'historical480_reads': 0}
    result = {'status': 'AUDIT_FAILED'}
    try:
        result = verify(p, counts)
    except BaseException as ex:
        result['error'] = {'type': type(ex).__name__, 'message': str(ex), 'traceback': traceback.format_exc()}
    finally:
        signal.alarm(0)
        result.update(counts=counts, protocol_sha256=a.protocol_sha, source_sha256=a.source_sha,
                      cpu_seconds=time.process_time() - cpu, wall_seconds=time.monotonic() - start,
                      maxrss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                      runtime={'python': sys.version, 'executable': sys.executable,
                               'affinity': sorted(os.sched_getaffinity(0)), 'nice': os.nice(0),
                               'resource_limits': {'AS': resource.getrlimit(resource.RLIMIT_AS),
                                                   'FSIZE': resource.getrlimit(resource.RLIMIT_FSIZE),
                                                   'NOFILE': resource.getrlimit(resource.RLIMIT_NOFILE),
                                                   'CPU': resource.getrlimit(resource.RLIMIT_CPU)},
                               'numpy_imported': 'numpy' in sys.modules,
                               'torch_imported': 'torch' in sys.modules})
        raw = jb(result)
        assert len(raw) <= 512 * 1024
        with (out / 'RESULT.json').open('xb') as f:
            f.write(raw)
            f.flush()
            os.fsync(f.fileno())
        (out / 'OUTPUT_MANIFEST.json').write_bytes(jb([{'path': 'RESULT.json', 'bytes': len(raw), 'sha256': sha(raw)}]))
        print(json.dumps({k: v for k, v in result.items() if k != 'rows'}, sort_keys=True))
    return 0 if result['status'] == 'EXISTING_EXACT_UPPER_BOUNDS_INDEPENDENTLY_VERIFIED' else 1


if __name__ == '__main__':
    raise SystemExit(main())
