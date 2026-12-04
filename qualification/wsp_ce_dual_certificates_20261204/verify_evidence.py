"""Offline archive verification; no feature-array or external-path reads."""
import hashlib
import io
import json
from fractions import Fraction
from pathlib import Path
import sys
import zipfile
import numpy as np


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def load(root, relative):
    return json.loads((root / relative).read_bytes())


def payload(value, pin):
    require(list(value.shape) == pin['shape'], 'payload shape')
    require(value.dtype.str == pin['dtype_str'], 'payload dtype')
    require(value.nbytes == pin['bytes'], 'payload byte length')
    require(sha(value.tobytes(order='C')) == pin['sha256'], 'payload digest')


def run(root):
    manifest = load(root, 'MANIFEST.json')
    for relative, pin in manifest['files'].items():
        path = root / relative
        require(not path.is_symlink() and path.is_file(), 'regular archived file')
        raw = path.read_bytes()
        require(len(raw) == pin['bytes'] and sha(raw) == pin['sha256'], relative)
    primary_plan = load(root, 'primary/PLAN.json')
    for name, digest in primary_plan['source_sha256'].items():
        require(sha((root / 'primary' / name).read_bytes()) == digest, 'primary source')
    independent_plan = load(root, 'independent/PLAN.json')
    for name, digest in independent_plan['executed_sources'].items():
        require(sha((root / 'independent' / name).read_bytes()) == digest, 'independent source')
    require(sha((root / 'independent/PLAN.md').read_bytes()) == independent_plan['narrative_sha256'], 'narrative')
    certificate = load(root, 'primary/CERTIFIED_GAPS.json')
    audit = load(root, 'independent/INDEPENDENT_AUDIT.json')
    witnesses = load(root, 'primary/WITNESSES.json')
    index = load(root, 'evidence/FROZEN_BINARY_INDEX.json')
    require(certificate['plan_sha256'] == sha((root / 'primary/PLAN.json').read_bytes()), 'primary plan')
    require(certificate['witnesses_sha256'] == sha((root / 'primary/WITNESSES.json').read_bytes()), 'witness document')
    require(audit['plan_sha256'] == sha((root / 'independent/PLAN.json').read_bytes()), 'independent plan')
    require(audit['inputs']['main_certificate']['sha256'] == sha((root / 'primary/CERTIFIED_GAPS.json').read_bytes()), 'main result pin')
    old_seal = load(root, 'prior_identity/v1_SELECTION_SEAL.json')
    new_seal = load(root, 'prior_identity/v2_SELECTION_SEAL.json')
    require(sha((root / 'prior_identity/v1_SELECTION_SEAL.json').read_bytes()) == index['source_v1_seal']['sha256'], 'v1 seal')
    require(sha((root / 'prior_identity/v2_SELECTION_SEAL.json').read_bytes()) == index['source_v2_seal']['sha256'], 'v2 seal')
    old = {(row['key'], row['method']): row for row in old_seal['selected']}
    new = {row['key']: row for row in new_seal['selected'] if row['role'] == 'primary'}
    keys = [f'{seed}/{arm}/native' for seed in primary_plan['seeds'] for arm in primary_plan['arms']]
    for values in [certificate['rows'], audit['rows'], witnesses['witnesses'], index['heads']]:
        require([row['key'] for row in values] == keys and len(values) == 12, 'twelve-head identity/order')
    archive_raw = (root / 'evidence/FROZEN_HEADS_AND_Q.zip').read_bytes()
    require(len(archive_raw) == index['archive']['bytes'] and sha(archive_raw) == index['archive']['sha256'], 'binary archive')
    entries = {row['archive_path']: row['original'] for row in index['entries']}
    require(len(entries) == len(index['entries']) == 24, 'archive entry count')
    S, scale = 1 << 52, 1 << 128
    require(certificate['target_rational'] == [1, 10000000], 'fixed target')
    require(primary_plan['dual_denominator'] == S, 'fixed Q denominator')
    with zipfile.ZipFile(io.BytesIO(archive_raw)) as archive:
        require(len(archive.namelist()) == 24 and set(archive.namelist()) == set(entries), 'exact archive directory')
        for name, pin in entries.items():
            require(not name.startswith('/') and '..' not in Path(name).parts, 'archive path')
            raw = archive.read(name)
            require(len(raw) == pin['bytes'] and sha(raw) == pin['sha256'], 'nested NPZ identity')
        for row, independent, witness, head in zip(certificate['rows'], audit['rows'], witnesses['witnesses'], index['heads']):
            key, cid = row['key'], row['candidate_id']
            require(cid == independent['candidate_id'] == witness['candidate_id'] == head['candidate_id'], 'candidate identity')
            require(old[key, 'ce'] == head['v1_selected'] and new[key] == head['v2_selected'], 'prior selection chain')
            require(cid == old[key, 'ce']['candidate_id'] == new[key]['candidate_id'], 'primary candidate')
            require(witness['saved_model'] == new[key]['candidate_arrays'], 'source model pin')
            penalty = Fraction(*map(int, witness['penalty_dyadic']))
            require(penalty > 0 and row['penalty_dyadic'] == head['penalty_dyadic'], 'positive exact penalty')
            require(penalty == Fraction.from_float(head['v1_candidate']['parameter']) == Fraction.from_float(head['v2_candidate']['parameter']), 'unchanged lambda')
            for kind, pin in [('witness_arrays', witness['witness']), ('frozen_v2_models', witness['saved_model'])]:
                name = kind + '/' + Path(pin['path']).name
                require(entries[name] == pin, 'witness/model original file identity')
                with np.load(io.BytesIO(archive.read(name)), allow_pickle=False) as values:
                    if kind == 'witness_arrays':
                        require(values.files == ['Q'], 'Q archive keys')
                        Q = values['Q']
                        payload(Q, head['selected_payloads']['Q'])
                    else:
                        W, b = values[cid + '_W'], values[cid + '_b']
                        payload(W, head['selected_payloads']['W'])
                        payload(b, head['selected_payloads']['b'])
                        require(W.dtype == b.dtype == np.float64 and np.isfinite(W).all() and np.isfinite(b).all(), 'finite F64 model')
            require(Q.dtype == np.int64 and Q.shape == (1845, 12), 'Q shape/type')
            integers = Q.tolist()
            require(all(all(0 <= q <= S for q in r) and sum(r) == S for r in integers), 'exact Q rows')
            counts = independent['class_counts']
            require(len(counts) == 12 and sum(counts) == 1845, 'retained class counts')
            require([sum(r[k] for r in integers) for k in range(12)] == [S * c for c in counts], 'exact Q columns')
            for name in ['primal', 'dual']:
                lo, hi = [Fraction(int(value), scale) for value in row[name + '_grid']]
                ilo, ihi = map(Fraction, independent[name + '_decimal'])
                require(lo <= ilo <= ihi <= hi, 'complete directed interval containment')
            gap = int(row['primal_grid'][1]) - int(row['dual_grid'][0])
            require(gap == int(row['gap_upper_grid']) >= 0, 'exact gap subtraction')
            require(gap * 10000000 <= scale and row['bound_meets_target'] is True, 'original target')
            require(independent['exact_Q_margins_verified'] is True and independent['entire_independent_intervals_inside_main'] is True, 'audit flags')
    require(certificate['all_heads_meet_target'] is True and audit['passed'] is True, 'aggregate pass')
    require(certificate['production_admission'] is False and audit['production_admission'] is False, 'research scope')
    print(json.dumps({'passed': True, 'manifest_files': len(manifest['files']), 'heads': 12,
                      'byte_exact_npz_files': 24, 'complete_interval_containments': 24,
                      'exact_Q_row_column_constraints': True, 'feature_arrays_opened': 0,
                      'objectives_recomputed': False, 'production_admission': False}, sort_keys=True))


if __name__ == '__main__':
    run(Path(sys.argv[1] if len(sys.argv) > 1 else '.').resolve())
