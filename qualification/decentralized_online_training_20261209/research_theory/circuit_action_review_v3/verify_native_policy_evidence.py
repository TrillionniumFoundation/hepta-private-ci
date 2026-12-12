"""Independently recompute native policy identities from archived profile bytes.

Read-only with respect to evidence. No executable or archived source is run.
The output is an integrity/consistency comparison, not origin authentication.
"""
import argparse
import hashlib
import json
from pathlib import Path
import struct


def sha(raw):
    return hashlib.sha256(raw).digest()


def ident(value):
    raw = value.encode('utf-8')
    return struct.pack('>Q', len(raw)) + raw


def head_digest(head, generation, encoder):
    raw = b'hepta.neuron.cell-head.v1' + ident(head['cell_id'])
    raw += struct.pack('>Q', generation) + encoder
    raw += struct.pack('>QQq', head['input_width'], head['action_width'], head['abstain_threshold_q24'])
    for values in (head['weights_q24'], head['bias_q24']):
        raw += struct.pack('>Q', len(values))
        raw += b''.join(struct.pack('>q', value) for value in values)
    answer = sha(raw)
    if 'expected_head_digest' in head and answer.hex() != head['expected_head_digest']:
        raise ValueError('PROFILE_HEAD_DIGEST_DIFFERS')
    return answer


def policy_digest(profile):
    encoder = (bytes.fromhex(profile['encoder_digest']) if profile['profile'].endswith('.v2')
               else sha(profile['encoder_identity'].encode('utf-8')))
    generation = profile['generation']
    router = head_digest(profile['router'], generation, encoder)
    candidates = b'hepta.cell-circuit.candidates.v1\0'
    for branch in profile['branches']:
        candidates += ident(branch['edge_id']) + head_digest(branch['head'], generation, encoder)
    candidates += ident(profile['abstain_edge'])
    material = (b'hepta.cell-circuit.route-policy.v1\0' + router + sha(candidates)
                + sha(profile['input_schema'].encode('utf-8'))
                + sha(profile['output_schema'].encode('utf-8'))
                + struct.pack('>q', profile['minimum_margin_q24']))
    return sha(material).hex()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--evidence', type=Path, required=True)
    parser.add_argument('--result', type=Path, required=True)
    args = parser.parse_args()
    root = args.evidence.resolve()
    profiles = {}
    for path in sorted(root.rglob('*.json')):
        if path.stat().st_size > 20*1024*1024:
            continue
        raw = path.read_bytes()
        try:
            value = json.loads(raw)
        except (ValueError, UnicodeDecodeError):
            continue
        if isinstance(value, dict) and value.get('profile') in (
                'hepta.native.cell-circuit.v1', 'hepta.native.cell-circuit.v2'):
            profiles[sha(raw).hex()] = (path, value)
    verified = []
    for path in sorted(root.rglob('*.jsonl')):
        if path.stat().st_size > 20*1024*1024:
            continue
        for index, line in enumerate(path.read_text().splitlines()):
            row = json.loads(line)
            if not isinstance(row, dict) or row.get('phase') not in ('prepare', 'resume'):
                continue
            if 'policy_digest' not in row or 'profile_digest' not in row:
                continue
            if row['profile_digest'] not in profiles:
                raise ValueError('ROW_PROFILE_BYTES_MISSING: '+str(path))
            profile_path, profile = profiles[row['profile_digest']]
            expected = policy_digest(profile)
            if expected != row['policy_digest']:
                raise ValueError('NATIVE_POLICY_DIGEST_DIFFERS: '+str(path))
            verified.append({
                'profile_file': str(profile_path.relative_to(root)),
                'row_file': str(path.relative_to(root)), 'row': index,
                'phase': row['phase'], 'policy_digest': expected,
                'profile_sha256': row['profile_digest'],
                'selected_edge': row.get('selected_edge'),
            })
    if not verified:
        raise ValueError('NO_NATIVE_ROWS')
    result = {'status': 'ALL_OBSERVED_NATIVE_POLICY_IDENTITIES_MATCH_EXACT_PROFILE_BYTES',
              'evidence_root': str(root), 'profile_byte_hashes_indexed': len(profiles),
              'native_rows_verified': len(verified), 'rows': verified,
              'native_processes_executed_by_this_verifier': 0,
              'origin_authenticated': False, 'production_authority_claimed': False}
    with args.result.open('x') as handle:
        json.dump(result, handle, indent=2)
        handle.write('\n')
    print(json.dumps({k: v for k, v in result.items() if k != 'rows'}, indent=2))


if __name__ == '__main__':
    main()
