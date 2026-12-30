"""Freeze the public proof, original reviewed text and exact response diff."""
import difflib
import hashlib
import json
from pathlib import Path

R = Path(__file__).resolve().parent
B = R.parents[1]


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def write(name, value):
    p = R / name
    with p.open('x') as f:
        f.write(json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + '\n')


before = (R / 'provenance/THEORY.peer_reviewed.original.md').read_bytes()
after = (R / 'THEORY_ZH.md').read_bytes()
assert pin(before)['sha256'] == '31fb74221a0572b815fa7f2dd555a185df1df8c566cb46eea28a64335b1cf64d'
peer = B / 'ndu_theory/reachable_policy_and_hard_drift_peer_v1/REVIEW_ZH.md'
assert pin(peer.read_bytes())['sha256'] == '5615bd4dcc62d6f659f787fecda91638c47b5795fde6adb121acc0bda8ee4fc3'
patch = ''.join(difflib.unified_diff(before.decode().splitlines(True), after.decode().splitlines(True),
    fromfile='independently_reviewed_original', tofile='root_revised_theory'))
with (R / 'PEER_RESPONSE_EXACT.patch').open('x') as f:
    f.write(patch)
write('PEER_RESPONSE.json', {
    'schema': 'ndu.reachable-policy.hard-drift.peer-response.v1',
    'peer_review': pin(peer.read_bytes()), 'reviewed_original': pin(before), 'revised_theory': pin(after),
    'exact_patch': pin(patch.encode()),
    'changes': ['Correct original ROOT_EXPOSURE_THEORY_ZH.md reference',
                'Specify complete root prefix 10P + common and flow refine + 4P',
                'Add uniform cash-box induction for every interpolated hard table',
                'Add initial weighted error bound 81/128 max + 47/128 min'],
    'new_code_or_scientific_execution': False,
    'parent_frozen_sources_modified': False,
    'original_math_peer_conditions_retained': True})
files = {}
for p in sorted(R.rglob('*')):
    if p.is_file() and p.name != 'SOURCE_MANIFEST.json':
        files[p.relative_to(R).as_posix()] = pin(p.read_bytes())
write('SOURCE_MANIFEST.json', {
    'schema': 'ndu.reachable-policy.hard-drift.source-manifest.v1',
    'files': files, 'actual': None, 'math_scope': 'Finite fixed-policy DAG and common cash-box conditions',
    'new_all_blockers_closed_claim': False})
print(json.dumps({'files': len(files), 'theory': pin(after), 'manifest': pin((R / 'SOURCE_MANIFEST.json').read_bytes())}))
