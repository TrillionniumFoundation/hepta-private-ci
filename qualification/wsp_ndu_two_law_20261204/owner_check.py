"""Optional owner-only exact parameter readback; no inference or optimization."""
if not __debug__:
    raise RuntimeError('This verifier requires assertions; do not use -O or PYTHONOPTIMIZE.')

from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import struct


def changed(a, b, prefix=()):
    assert type(a) is type(b)
    if isinstance(a, dict):
        assert set(a) == set(b)
        return [p for k in a for p in changed(a[k], b[k], prefix+(k,))]
    if isinstance(a, list):
        assert len(a) == len(b)
        return [p for i, (x, y) in enumerate(zip(a, b)) for p in changed(x, y, prefix+(i,))]
    same = struct.pack('<d', a) == struct.pack('<d', b) if isinstance(a, float) else a == b
    return [] if same else [prefix]


def check(mapping_path, root, responses, math):
    mapping = json.loads(Path(mapping_path).read_bytes())
    pins = json.loads((root/'OWNER_INPUTS.json').read_bytes())['omitted']
    identities = {p['sha256']: p['bytes'] for p in pins}
    loaded = {}

    def get(digest):
        if digest not in loaded:
            raw = Path(mapping[digest]).read_bytes()
            assert len(raw) == identities[digest] and hashlib.sha256(raw).hexdigest() == digest
            loaded[digest] = json.loads(raw)
        return loaded[digest]

    joint_digest = responses['joint']['candidate_sha256']
    joint = get(joint_digest); original_digest = responses['joint']['original_sha256']
    original = get(original_digest)
    assert all(p[:2] in (('network', 'w2'), ('network', 'b2')) for p in changed(original, joint))
    plan = json.loads((root/'04_v2_weight_edit/PLAN.json').read_bytes())
    audits = [get(plan['inputs']['audit_'+wid]['sha256']) for wid in ('0000', '0032')]
    results = {}
    for name, expected_count in (('v1', 11), ('v2', 39), ('gradient', 147)):
        model = get(responses[name]['candidate_sha256']); paths = changed(joint, model)
        assert len(paths) == expected_count
        assert all((len(p) == 4 and p[:2] == ('network', 'w2') and p[2] in range(3)) or
                   (len(p) == 3 and p[:2] == ('network', 'b2') and p[2] in range(3)) for p in paths)
        before = [F(v) for a in range(3) for v in joint['network']['w2'][a]+[joint['network']['b2'][a]]]
        head = [F(v) for a in range(3) for v in model['network']['w2'][a]+[model['network']['b2'][a]]]
        delta = [b-a for a, b in zip(before, head)]
        assert sum(map(abs, delta)) <= 128 and max(map(abs, delta)) <= 16
        gaps = []
        for wi in (0, 1):
            rows = responses[name]['worlds'][wi]['rows']; audit = audits[wi]
            assert audit['checkpoint_sha256'] == original_digest and len(audit['rows']) == len(rows)
            for row, old in zip(rows, audit['rows']):
                assert row['state_sha256'] == old['state_sha256'] and row['state_key_hex'] == old['state_key_hex']
                assert row['legal'] == old['legal']
                hidden = math.exact_float_words(old['hidden_f64_le_hex'])
                assert len(hidden) == 49 and hidden[-1] == 1
                scores = list(math.exact_float_words(row['candidate_scores_f64_le_hex']))
                for a in (1, 2, 3):
                    scores[a] = sum((hidden[j]*head[(a-1)*49+j] for j in range(49)), F(0))
                legal = [a for a, yes in enumerate(row['legal']) if yes]
                action = max(legal, key=lambda a: (scores[a], -a))
                assert action == row['candidate_action']
                cont = [a for a in (1, 2, 3) if a in legal]
                terminal = max((a for a in (0, 4, 5) if a in legal), key=lambda a: (scores[a], -a))
                competitors = [terminal]+[a for a in cont if a != action] if action in cont else cont
                gaps.extend(scores[action]-scores[a] for a in competitors)
        assert len(gaps) == 651 and min(gaps) >= F(1, 1048576)
        results[name] = {'changed_words': len(paths), 'exact_l1': str(sum(map(abs, delta))),
            'exact_linf': str(max(map(abs, delta))), 'minimum_affine_margin': str(min(gaps)), 'constraints': len(gaps)}
    return {'performed': True, 'owner_files_hashed': len(loaded), 'models': results,
        'scope': 'Exact serialized checkpoint and frozen-hidden affine readback; no new native inference, execution authentication, training, or solver call.'}
