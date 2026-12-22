"""Posthoc rank certificate on saved, already exposed responses. No model calls."""
from __future__ import annotations

import argparse
from fractions import Fraction
import gzip
import hashlib
import json
import math
from pathlib import Path
import resource
import struct
import time
import zipfile


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def number(value):
    return {'float_hex': value.hex(), 'word_u64': struct.unpack('<Q', struct.pack('<d', value))[0],
            'exact_rational': str(Fraction.from_float(value))}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--qualification', type=Path, required=True)
    ap.add_argument('--parameters', type=Path, required=True)
    ap.add_argument('--out', type=Path, required=True)
    a = ap.parse_args()
    a.out.mkdir(parents=True, exist_ok=False)
    start, cpu = time.monotonic(), time.process_time()
    inp = a.qualification
    input_raw = (inp / 'INPUT_INDEX.json').read_bytes()
    output_raw = (inp / 'OUTPUT_MANIFEST.json').read_bytes()
    qualification_raw = (inp / 'PROTOCOL.json').read_bytes()
    index = json.loads(input_raw)['cases']
    outputs = json.loads(output_raw)
    old_protocol = json.loads(qualification_raw)
    protected_id, target_id = 'old33_00_old_00', 'exposed128_iid_00'
    targets = [11, 14, 17, 20]
    cases = {row['case_id']: row for row in index}
    entries = {}
    for cid in (protected_id, target_id):
        name = f"{cases[cid]['ordinal']:03d}_{cid}"
        rows = [row for row in outputs if row['path'].endswith(f'/{name}/GATE.f64le.gz')]
        assert len(rows) == 1
        entries[cid] = rows[0]
    protocol = {
        'identity': 'wsp0b80-aspire-saved-onegate-rank-diagnostic-20261221-r1',
        'scope': 'Posthoc explanation of one fixed already exposed candidate family; no fresh validation or candidate selection',
        'parent_checkpoint_sha256': 'e6e85fcf88331ac130ac08ca2cd0afcf1482d8526abd6542664ee71360de7de4',
        'parameter_sha256': '90d6ad0792024e4a29a6ecb079154f67986f690811ff8051c00b1f4c97328279',
        'protected_case': protected_id, 'protected_rows': list(range(cases[protected_id]['states'])),
        'target_case': target_id, 'target_rows': targets,
        'response': 'phi=max(0,saved_binary64_gate); incoming gate fixed; one outgoing WAIT coefficient',
        'algebraic_contract': 'Exact preservation of the fixed protected WAIT readout, stronger than preserving argmax or NDU',
        'runtime_contract': 'Original accepted alpha family is +0 or 2**k with integer k>=0; finite original scalar operations',
        'qualification_protocol': pin(qualification_raw), 'input_index': pin(input_raw),
        'output_manifest': pin(output_raw), 'gate_inputs': entries,
        'e6_archive': old_protocol['e6_archive'],
        'e6_archive_pin': old_protocol['file_inputs'][old_protocol['e6_archive']],
        'model_forwards': 0, 'gate_forwards': 0, 'DP_evaluations': 0, 'gradient_steps': 0,
        'new_weights_written': 0,
    }
    (a.out / 'PROTOCOL.json').write_text(json.dumps(protocol, indent=2) + '\n')
    parameter_raw = a.parameters.read_bytes()
    assert pin(parameter_raw) == {'bytes': 696, 'sha256': protocol['parameter_sha256']}
    assert struct.unpack('<87d', parameter_raw)[86] == 1.0
    gates = {}
    for cid, entry in entries.items():
        raw = Path(entry['path']).read_bytes()
        assert pin(raw) == {key: entry[key] for key in ('bytes', 'sha256')}
        raw = gzip.decompress(raw)
        assert len(raw) == 8 * cases[cid]['states']
        values = struct.unpack('<' + str(cases[cid]['states']) + 'd', raw)
        assert all(math.isfinite(x) for x in values)
        gates[cid] = tuple(max(0.0, x) for x in values)
    archive = Path(old_protocol['e6_archive'])
    expected_archive = protocol['e6_archive_pin']
    with archive.open('rb') as stream:
        archive_hash = hashlib.file_digest(stream, 'sha256').hexdigest()
    assert archive.stat().st_size == expected_archive['bytes'] and archive_hash == expected_archive['sha256']
    with zipfile.ZipFile(archive) as z:
        parent = z.read(cases[protected_id]['e6_forward_entry'])
    assert pin(parent) == cases[protected_id]['e6_forward_pin']
    candidate_entries = [row for row in outputs if row['path'].endswith('/000_old33_00_old_00/CANDIDATE_Q6.f64le.gz')]
    assert len(candidate_entries) == 1
    centry = candidate_entries[0]
    candidate = Path(centry['path']).read_bytes()
    assert pin(candidate) == {key: centry[key] for key in ('bytes', 'sha256')}
    candidate = gzip.decompress(candidate)
    assert len(candidate) == 48 * cases[protected_id]['states']
    witnesses = []
    for row, phi in enumerate(gates[protected_id]):
        if phi <= 0:
            continue
        original = struct.unpack_from('<d', parent, row * 400 + 8)[0]
        edited = struct.unpack_from('<d', candidate, row * 48 + 8)[0]
        assert math.isfinite(original) and math.isfinite(edited)
        witnesses.append({'state': row, 'phi': number(phi), 'parent_WAIT_Q': number(original),
                          'saved_alpha1_WAIT_Q': number(edited), 'strict_stored_increase': edited > original})
    target_phi = [gates[target_id][row] for row in targets]
    rank_c = int(bool(witnesses))
    rank_t = int(any(value > 0 for value in target_phi))
    rank_joint = max(rank_c, rank_t)
    exact_witness = next((row for row in witnesses if row['strict_stored_increase']), None)
    assert rank_c == 1 and rank_t == 1 and exact_witness is not None
    result = {
        'identity': protocol['identity'], 'completed': True,
        'rank_method': 'One exact column: rank is one iff any rational entry is nonzero; no SVD threshold',
        'protected_row_count': len(gates[protected_id]), 'protected_positive_rows': len(witnesses),
        'target_row_count': len(target_phi), 'target_phi': [number(x) for x in target_phi],
        'rank_protected': rank_c, 'rank_target': rank_t, 'rank_stacked': rank_joint,
        'kernel_dimension': 1 - rank_c, 'effective_target_rank': rank_joint - rank_c,
        'conclusion': 'Only alpha=0 exactly preserves protected readouts with this incoming gate fixed; no nonzero target correction is available under that contract.',
        'runtime_witness': exact_witness,
        'runtime_family_conclusion': 'alpha=1 already increases one protected stored WAIT Q; monotonic round-to-nearest multiplication/addition implies every admitted finite alpha=2**k (k>=0) also changes it. +0 is the only admitted scale preserving that witness.',
        'limits': ['This exact-Q contract is stronger than preserving actions or value.',
                   'Does not exclude new gate directions, independent channels, different readouts, or a softer preservation budget.',
                   'No claim of fresh generalization, global NDU optimality, or native HIA execution.'],
        'model_forwards': 0, 'gate_forwards': 0, 'DP_evaluations': 0, 'gradient_steps': 0,
        'new_weights_written': 0, 'wall_seconds': time.monotonic() - start,
        'cpu_seconds': time.process_time() - cpu,
        'maxrss_kib': resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        'provenance': {'parent_member': cases[protected_id]['e6_forward_pin'],
                       'candidate_member': {key: centry[key] for key in ('path', 'bytes', 'sha256')}},
    }
    (a.out / 'RESULT.json').write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
