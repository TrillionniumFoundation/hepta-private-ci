"""Post-result read-only archive consistency; no DP, inference, solver or entropy draw."""
if not __debug__:
    raise RuntimeError('Assertions are required; optimized Python is not supported.')

from fractions import Fraction as F
import gzip
import hashlib
import json
import lzma
import math
from pathlib import Path
import struct
import time

ROOT = Path(__file__).resolve().parent
sha = lambda b: hashlib.sha256(b).hexdigest()


def parsed(relative):
    return json.loads(original(relative))


def original(relative):
    if relative not in ARCHIVES:
        return (ROOT / relative).read_bytes()
    item = ARCHIVES[relative]
    packed = b''.join((ROOT / name).read_bytes() for name in item['parts'])
    assert item['codec'] == 'xz' and len(packed) == item['packed_bytes']
    assert sha(packed) == item['packed_sha256']
    raw = lzma.decompress(packed)
    assert len(raw) == item['raw_bytes'] and sha(raw) == item['raw_sha256']
    return raw


def counts(rows, comparison):
    pairs = [(F(r['deltas'][comparison]['lo']), F(r['deltas'][comparison]['hi'])) for r in rows]
    assert all(lo <= hi for lo, hi in pairs)
    return dict(total=len(pairs), nonnegative=sum(lo >= 0 for lo, hi in pairs),
        strict_positive=sum(lo > 0 for lo, hi in pairs), exact_zero=sum(lo == hi == 0 for lo, hi in pairs),
        strict_negative=sum(hi < 0 for lo, hi in pairs),
        retention_unresolved=sum(lo < 0 <= hi for lo, hi in pairs))


start = time.process_time()
manifest = json.loads((ROOT / 'MANIFEST.json').read_bytes())
assert manifest['scope'] == 'public-retained-evidence-consistency-not-execution-authentication'
actual = {str(p.relative_to(ROOT)) for p in ROOT.rglob('*') if p.is_file()}
assert actual - set(manifest['excluded_post_manifest']) == set(manifest['files'])
for name, pin in manifest['files'].items():
    assert not Path(name).is_absolute() and '..' not in Path(name).parts
    raw = (ROOT / name).read_bytes()
    assert len(raw) == pin['bytes'] <= 500 * 1024 and sha(raw) == pin['sha256'], name
ARCHIVES = json.loads((ROOT / 'ARCHIVE_INDEX.json').read_bytes())['entries']
for name in ARCHIVES:
    original(name)
plan = parsed('PLAN.json'); plan_hash = sha(original('PLAN.json'))
private = {f'owner_models/{n}.json' for n in ('original', 'belief_only', 'joint', 'v2')}
assert len(plan['input_files']) == 23
for name, pin in plan['input_files'].items():
    if name in private:
        assert not (ROOT / name).exists()
        continue
    raw = original(name)
    assert sha(raw) == pin['sha256'] and len(raw) == pin['bytes']
freeze = parsed('FREEZE.json'); seed = parsed('generated/SEED.json')
generation = parsed('generated/GENERATION.json'); seal = parsed('PRE_NATIVE_SEAL.json')
assert freeze['input_files'] == plan['input_files']
assert freeze['plan_sha256'] == seed['plan_sha256'] == generation['plan_sha256'] == seal['plan_sha256'] == plan_hash
assert freeze['monotonic_ns'] < seed['draw_monotonic_ns'] < seal['monotonic_ns']
assert seal['seed_sha256'] == generation['seed_receipt_sha256'] == sha(original('generated/SEED.json'))
assert seal['generation_sha256'] == sha(original('generated/GENERATION.json'))
nonce = bytes.fromhex(seed['nonce_hex']); assert len(nonce) == 32
assert seed['candidate_sha256'] == plan['models']['v2'] and seed['explicit_world_seed_entropy_draws'] == 1
assert str(int(sha(b'hepta-v2-prospective-v1\0' + nonce + bytes.fromhex(plan_hash)), 16)) == seed['seed_base']
protocol = parsed('sources/hcsn/digital_joint_20261102/joint_protocol.json')
assert parsed('generated/CHALLENGE_PROTOCOL.json') == dict(protocol, confirmation_seed_base=int(seed['seed_base']))
known = parsed('sources/KNOWN_SCHEDULE13_UNION.json'); assert len(known) == len(set(known)) == 17076
assert generation['status'] == 'DRAW_COMPLETE' and [w['split'] for w in generation['worlds']] == ['iid', 'ood']
for world in generation['worlds']:
    raw = original(world['public_path']); public = json.loads(raw)
    assert sha(raw) == world['public_sha256']
    fingerprint = sha(json.dumps({k: public[k] for k in plan['schedule_fields']}, sort_keys=True, separators=(',', ':'), allow_nan=False).encode())
    assert fingerprint == world['schedule13_sha256'] and fingerprint not in known
    for name, digest in world['cohort']['files'].items():
        assert sha(original('generated/' + name)) == digest
    old_path = 'generated/' + world['cohort']['records'][0]['id'] + '/public.json'
    old = parsed(old_path); assert sha(original(old_path)) == world['original_generated_public_sha256']
    assert public == dict(old, id=plan['challenge_namespace'] + '/' + old['id'])
assert len({w['schedule13_sha256'] for w in generation['worlds']}) == 2
inputs = parsed('native/INPUTS.json'); execution = parsed('native/EXECUTION.json')
assert inputs['worlds'] == [{'path': w['public_path'], 'sha256': w['public_sha256']} for w in generation['worlds']]
assert execution['status'] == 'COMPLETE' and execution['native_process_invocations'] == 3
assert execution['plan_sha256'] == plan_hash and execution['payload_sha256'] == seal['payload_sha256']
assert execution['binary_sha256'] == plan['native_binary_sha256']
responses = {}; argmax_checks = 0
for name in ('belief_only', 'joint', 'v2'):
    pin = inputs['responses'][name]; packed = original('native/' + pin['file']); raw = gzip.decompress(packed)
    run = next(r for r in execution['runs'] if r['candidate'] == name)
    assert run['exit_code'] == 0 and run['timeout'] is False
    assert sha(packed) == pin['sha256'] == run['response_gzip_sha256']
    assert sha(raw) == run['response_sha256'] and len(raw) == run['response_bytes']
    response = json.loads(raw); responses[name] = response
    assert response['candidate_sha256'] == plan['models'][name] and response['original_sha256'] == plan['models']['original']
    assert response['request_sha256'] == run['request_sha256']
    assert response['source_identity'] == parsed('sources/NATIVE_SOURCE_IDENTITY.json')
    assert response['external_hidden_scores_or_graphs_accepted'] is False and len(response['worlds']) == 2
    for wi, world in enumerate(response['worlds']):
        assert world['public_sha256'] == inputs['worlds'][wi]['sha256']
        for index, row in enumerate(world['rows']):
            raw_state = bytes.fromhex(row['state_key_hex'])
            assert row['native_state_index'] == index and sha(raw_state) == row['state_sha256'] and json.loads(raw_state) == row['state']
            for field, action in [('candidate_scores_f64_le_hex', 'candidate_action'), ('baseline_scores_f64_le_hex', 'baseline_action')]:
                scores = struct.unpack('<6d', bytes.fromhex(row[field])); assert all(math.isfinite(v) for v in scores)
                assert len(row['legal']) == 6 and all(type(v) is bool for v in row['legal'])
                winner = max((i for i, legal in enumerate(row['legal']) if legal), key=lambda i: (scores[i], -i))
                assert winner == row[action]; argmax_checks += 1
for name, response in responses.items():
    for world, baseline in zip(response['worlds'], responses['joint']['worlds']):
        assert len(world['rows']) == len(baseline['rows'])
        for row, other in zip(world['rows'], baseline['rows']):
            assert set(row) == set(other)
            assert all(row[k] == other[k] for k in row if k not in ('candidate_action', 'candidate_scores_f64_le_hex'))
result = parsed('evaluation/RESULT.json')
assert result['plan_sha256'] == plan_hash and result['status'] == 'FAIL' and not result['preseed_exposed_fixture']
assert len(result['worlds']) == 4
negative = unresolved = 0
for world in result['worlds']:
    packed = original('evaluation/' + world['details_path']); assert sha(packed) == world['details_sha256']
    detail = json.loads(gzip.decompress(packed)); rows = detail['rows']; zero = [r for r in rows if r['cost_raw'] == 0]
    assert (detail['world'], detail['law'], detail['native_states']) == (world['world'], world['law'], world['native_states'])
    assert len(rows) == world['cost_contexts'] and len(zero) == world['native_states']
    for label, comparison in world['comparisons'].items():
        for selected, key in [(rows, 'all_cost_contexts'), (zero, 'state_cost_zero')]:
            c = counts(selected, label)
            assert all(comparison[key][k] == v for k, v in c.items())
        root = next(r['deltas'][label] for r in rows if r['state'] == r['cost_raw'] == 0)
        assert root == comparison['root_delta']
        if label.startswith('v2-'):
            negative += comparison['all_cost_contexts']['strict_negative']
            unresolved += comparison['all_cost_contexts']['retention_unresolved']
    assert world['comparisons']['v2-joint']['all_cost_contexts']['strict_negative'] == 7
assert negative == result['primary_negative_context_count_with_comparator_multiplicity'] == 839
assert unresolved == result['primary_unresolved_context_count_with_comparator_multiplicity'] == 0
assert argmax_checks == 3624
print(json.dumps({'archive_consistency': 'PASS', 'scientific_verdict': 'FAIL', 'manifest_sha256': sha((ROOT/'MANIFEST.json').read_bytes()),
    'public_files': len(manifest['files']), 'public_plan_pins': 19, 'owner_model_pins_not_publicly_verified': 4,
    'argmax_checks': argmax_checks, 'primary_negative_context_count_with_comparator_multiplicity': negative,
    'primary_unresolved': unresolved, 'dp_rerun': False, 'model_or_native_calls': 0, 'solver_calls': 0,
    'entropy_draws': 0, 'execution_authentication_claim': False, 'cpu_seconds': time.process_time()-start}, sort_keys=True, indent=2))
